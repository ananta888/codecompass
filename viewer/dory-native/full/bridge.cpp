// Laboratory entry only. Same graph for the synthetic GGUF and the verified DMix file.
#include "llama-context.h"
#include "models/models.h"
#include "ggml-cpu.h"
#include <algorithm>
#include <array>
#include <memory>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#ifdef __EMSCRIPTEN__
#include <emscripten.h>
#include <emscripten/heap.h>
EM_JS(void, load_progress, (float value), { Module['progress'](value); });
#else
static void load_progress(float) {}
#endif

namespace {
constexpr int slots = 3, limit = 32, batch = 128;
constexpr uint64_t ceiling = 3584ULL << 20;
struct State {
    int pos = 0, generated = 0;
    llama_token next = -1;
};
struct Runtime {
    llama_model * model = nullptr;
    llama_context * ctx = nullptr;
    ggml_backend_dev_t gpu = nullptr;
    std::array<State, slots> states{};
    std::vector<uint32_t> layers;
    std::vector<llama_token> prompt;
    std::vector<uint32_t> trace;
    bool tiny = false, invalid = false;
    int loops = 0;
    std::string report;
    char piece[1024]{};
    int length = 0;

    void clear() {
        if (ctx) llama_free(ctx);
        if (model) llama_model_free(model);
        ctx = nullptr;
        model = nullptr;
        states = {};
        layers.clear();
        trace.clear();
        prompt.clear();
        length = 0;
    }

    static bool observe(ggml_tensor * t, bool ask, void * arg) {
        auto & r = *static_cast<Runtime *>(arg);
        const bool gdn = t->op == GGML_OP_GATED_DELTA_NET;
        // Only ask for a GPU witness when the scheduler assigned real math to WebGPU.
        if (!r.ctx || (!gdn && (!r.gpu || (t->op != GGML_OP_MUL_MAT &&
            t->op != GGML_OP_SSM_CONV && t->op != GGML_OP_FLASH_ATTN_EXT)))) return false;
        auto backend = ggml_backend_sched_get_tensor_backend(r.ctx->get_sched(), t);
        auto dev = backend ? ggml_backend_get_device(backend) : nullptr;
        const bool web = dev && dev == r.gpu;
        if (ask) return gdn || web;
        // The pinned scheduler synchronizes this split before invoking the second callback.
        if (!backend || !(t->flags & GGML_TENSOR_FLAG_COMPUTE) || r.trace.size() >= 8192) {
            r.invalid = true;
            return false;
        }
        if (gdn) {
            unsigned il = 0;
            if (!ggml_backend_is_cpu(backend) || t->src[0]->ne[0] != 64 || t->src[2]->ne[0] != 32 ||
                std::sscanf(t->name, "dory-gdn-%u", &il) != 1 || il >= r.layers.size() ||
                r.layers[il] == UINT32_MAX || (r.gpu && ggml_backend_dev_supports_op(r.gpu, t))) {
                r.invalid = true;
                return false;
            }
            r.trace.insert(r.trace.end(), {0, il, r.layers[il]});
        } else if (web) {
            const unsigned code = t->op == GGML_OP_MUL_MAT ? 1 : t->op == GGML_OP_SSM_CONV ? 2 : 3;
            r.trace.insert(r.trace.end(), {code, 0, 0});
        } else r.invalid = true;
        return true;
    }

    void open(bool estimate) {
        llama_model_kv_override options[3]{};
        std::strcpy(options[0].key, "dory2.num_loops");
        options[0].tag = LLAMA_KV_OVERRIDE_TYPE_INT;
        options[0].val_i64 = loops;
        std::strcpy(options[1].key, "dory2.recurrent_kv_cache_mode");
        options[1].tag = LLAMA_KV_OVERRIDE_TYPE_STR;
        std::strcpy(options[1].val_str, "last_loop");
        auto mp = llama_model_default_params();
        mp.kv_overrides = options; // options[2] is the mandatory empty sentinel
        mp.load_mode = LLAMA_LOAD_MODE_NONE;
        mp.lazy_mode = LLAMA_LAZY_MODE_OFF;
        mp.use_extra_bufts = false;
        mp.no_alloc = estimate;
        mp.n_gpu_layers = gpu ? 999 : 0;
        mp.split_mode = LLAMA_SPLIT_MODE_NONE;
        mp.progress_callback = [](float progress, void *) { load_progress(progress); return true; };
#ifdef __EMSCRIPTEN__
        model = llama_model_load_from_file("/weights/model.gguf", mp);
#else
        model = llama_model_load_from_file(tiny ? "tiny.gguf" : "model.gguf", mp);
#endif
        if (!model || model->arch != LLM_ARCH_DORY2) throw std::runtime_error("Dory load failed");
        const auto & d = static_cast<const llama_model_dory2 &>(*model);
        if (d.n_loops != unsigned(loops) || d.physical.size() != d.n_input + d.n_recurrent*d.n_loops + d.n_output ||
            d.hparams.ssm_n_householder != 3 || d.hparams.ssm_d_state != 64 ||
            d.hparams.ssm_d_inner != d.hparams.ssm_dt_rank*32) throw std::runtime_error("wrong graph");
        layers.assign(d.physical.size(), UINT32_MAX);
        unsigned recurrent = 0, attention = 0;
        for (unsigned i = 0; i < d.physical.size(); ++i) {
            const auto p = d.physical[i];
            const bool shared = p >= d.n_input && p < d.n_input + d.n_recurrent;
            const auto kind = d.pattern[p];
            if (d.cache_layer[i] != (shared && kind == '*' ? p : i))
                throw std::runtime_error("wrong KV sharing");
            if (kind == 'M') {
                layers[i] = shared ? 1 + (i - d.n_input)/d.n_recurrent : 0;
                recurrent += shared;
            }
            attention += shared && kind == '*';
        }
        if (!recurrent || !attention) throw std::runtime_error("missing recurrent graph");
        bool q4 = false;
        for (const auto & item : d.tensors_by_name) {
            if (ggml_nbytes(item.second) > (512u << 20)) throw std::runtime_error("oversize tensor");
            q4 |= item.second->type == GGML_TYPE_Q4_K;
        }
        if (!q4) throw std::runtime_error("Q4_K tensor missing");
        auto cp = llama_context_default_params();
        cp.n_ctx = slots * 1024;
        cp.n_seq_max = slots;
        cp.n_outputs_max = slots;
        cp.n_outputs_max_per_seq = 1;
        cp.n_rs_seq = 0;
        cp.n_batch = cp.n_ubatch = batch;
        cp.n_threads = cp.n_threads_batch = 1;
        cp.kv_unified = false;
        cp.offload_kqv = cp.op_offload = gpu != nullptr;
        cp.type_k = cp.type_v = GGML_TYPE_F16;
        cp.cb_eval = observe;
        cp.cb_eval_user_data = this;
        ctx = llama_init_from_model(model, cp);
        if (!ctx || llama_n_ctx_seq(ctx) != 1024 || llama_n_seq_max(ctx) != slots ||
            ctx->get_cparams().kv_unified) throw std::runtime_error("wrong slot capacity");
        uint64_t weights = 0, cache = 0, compute = 0;
        for (const auto & entry : ctx->memory_breakdown()) {
            weights += entry.second.model;
            cache += entry.second.context;
            compute += entry.second.compute;
        }
        if (!weights || !cache || !compute || weights + cache + compute > ceiling)
            throw std::runtime_error("model, cache and scratch exceed budget");
        report = "{\"weights\":" + std::to_string(weights) + ",\"cache\":" + std::to_string(cache) +
            ",\"compute\":" + std::to_string(compute) + ",\"loops\":" + std::to_string(d.n_loops) +
            ",\"layers\":" + std::to_string(d.physical.size()) + ",\"slots\":3,\"attentionKV\":\"last_loop\"}";
    }

    void positions() const {
        for (int i = 0; i < slots; ++i)
            if (llama_memory_seq_pos_max(llama_get_memory(ctx), i) != states[i].pos - 1)
                throw std::runtime_error("slot position drift");
    }

    void reset(int id) {
        if (!ctx || id < 0 || id >= slots ||
            !llama_memory_seq_rm(llama_get_memory(ctx), id, -1, -1)) throw std::runtime_error("slot reset failed");
        states[id] = {};
        positions();
    }

    int step(int id, bool first) {
        if (!ctx || id < 0 || id >= slots) throw std::runtime_error("unknown slot");
        auto & state = states[id];
        const auto * vocab = llama_model_get_vocab(model);
        std::array<llama_token, batch> tokens{};
        int count = 1;
        if (first) {
            reset(id);
            if (tiny) {
                tokens = {1, 68 + id, 103, 55, 20 + id};
                count = 5;
            } else {
                // Only public synthetic prompts are accepted in this experiment.
                const std::string text = std::string("<|im_start|>system\nAnswer with one number.<|im_end|>\n") +
                    "<|im_start|>user\nMarker " + char('A' + id) + ": What is 2 + " + char('3' + id) +
                    "?<|im_end|>\n<|im_start|>assistant\n<think></think>\n\n";
                count = llama_tokenize(vocab, text.data(), text.size(), tokens.data(), batch, false, true);
            }
            if (count < 2 || count > batch || count + limit > 1024) throw std::runtime_error("prompt bounds");
            prompt.assign(tokens.begin(), tokens.begin() + count);
        } else {
            if (state.next < 0 || state.generated >= limit || state.pos >= 1024)
                throw std::runtime_error("invalid continuation");
            tokens[0] = state.next;
        }
        std::unique_ptr<llama_batch_ext, decltype(&llama_batch_ext_free)> input(
            llama_batch_ext_init(ctx), llama_batch_ext_free);
        if (!input) throw std::runtime_error("batch allocation");
        for (int i = 0; i < count; ++i) {
            llama_pos pos = state.pos + i;
            if (llama_batch_ext_add_token(input.get(), id, tokens[i]) != i ||
                !llama_batch_ext_set_pos(input.get(), i, &pos) ||
                !llama_batch_ext_set_output_logits(input.get(), i, i == count - 1))
                throw std::runtime_error("batch rejected");
        }
        trace.clear();
        invalid = false;
        if (llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, input.get()))
            throw std::runtime_error("decode failed");
        llama_synchronize(ctx);
        if (invalid) throw std::runtime_error("invalid backend placement");
        std::vector<unsigned> seen(layers.size());
        for (size_t j = 0; j < trace.size(); j += 3) if (trace[j] == 0) ++seen[trace[j+1]];
        for (size_t i = 0; i < layers.size(); ++i)
            if (seen[i] != unsigned(layers[i] != UINT32_MAX)) throw std::runtime_error("missing CPU GDN");
        state.pos += count;
        positions();
        const float * scores = llama_get_logits_ith(ctx, -1);
        const int n = llama_vocab_n_tokens(vocab);
        if (!scores || n < 1 || n > 131072) throw std::runtime_error("logit bounds");
        int best = 0;
        for (int i = 0; i < n; ++i) {
            if (!std::isfinite(scores[i])) throw std::runtime_error("nonfinite logits");
            if (scores[i] > scores[best]) best = i;
        }
        ++state.generated;
        state.next = tiny ? 70 + id : llama_vocab_is_eog(vocab, best) ? -1 : best;
        length = llama_token_to_piece(vocab, best, piece, sizeof(piece), 0, false);
        if (length < 0) throw std::runtime_error("invalid token piece");
        return state.next < 0 ? -1 : best;
    }
};
Runtime runtime;
std::string error;
template<class F> int checked(F fn) try {
    return fn();
} catch (const std::exception & e) {
    error = e.what();
    runtime.clear();
    return -2;
} catch (...) {
    runtime.clear();
    error = "runtime failure";
    return -2;
}
}

extern "C" {
const char * dory_version() {
#ifdef DORY_GPU
    return "c7a2009-full-v1-webgpu";
#else
    return "c7a2009-full-v1-cpu";
#endif
}
int dory_load(int loops, int tiny, int estimate) {
    return checked([&] {
        if (runtime.model || loops < 1 || loops > 4) throw std::runtime_error("invalid load");
        llama_backend_init();
#ifdef DORY_GPU
        runtime.gpu = ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_GPU);
        if (!runtime.gpu || std::strcmp(ggml_backend_reg_name(ggml_backend_dev_backend_reg(runtime.gpu)), "WebGPU"))
            throw std::runtime_error("WebGPU unavailable");
#endif
        runtime.loops = loops;
        runtime.tiny = tiny;
        runtime.open(estimate);
        if (estimate) runtime.clear();
        return 0;
    });
}
int dory_step(int slot, int first) { return checked([&] { return runtime.step(slot, first); }); }
int dory_reset(int slot) { return checked([&] { runtime.reset(slot); return 0; }); }
void dory_close() { runtime.clear(); llama_backend_free(); }
const char * dory_error() { return error.c_str(); }
const char * dory_report() { return runtime.report.c_str(); }
const char * dory_piece() { return runtime.piece; }
int dory_length() { return runtime.length; }
const uint32_t * dory_trace() { return runtime.trace.data(); }
int dory_count() { return runtime.trace.size(); }
const llama_token * dory_prompt() { return runtime.prompt.data(); }
int dory_tokens() { return runtime.prompt.size(); }
const float * dory_logits() { return llama_get_logits_ith(runtime.ctx, -1); }
int dory_vocab() { return llama_vocab_n_tokens(llama_model_get_vocab(runtime.model)); }
}
