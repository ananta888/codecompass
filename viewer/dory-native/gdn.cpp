// Fixed little-endian fixture protocol for run.mjs. No model loader or scheduler.
#include <ggml-cpp.h>
#include <ggml-cpu.h>

#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <vector>

namespace {
constexpr int keys = 64, values = 32, heads = 96, updates = 3;
constexpr int row = values * heads, state_size = row * keys;
static_assert(sizeof(float) == 4 && std::numeric_limits<float>::is_iec559);
static_assert(GGML_TYPE_F32 == 0);

struct History {
    std::vector<float> state = std::vector<float>(state_size);
    uint32_t position = 0;
};
using Slots = std::array<std::array<History, 2>, 3>;

void read_exact(void * data, size_t size) {
    if (std::fread(data, 1, size, stdin) != size) throw std::runtime_error("short fixture");
}

void emit(const void * data, size_t size) {
    if (std::fwrite(data, 1, size, stdout) != size) throw std::runtime_error("result write failed");
}

void describe(const ggml_tensor * tensor) {
    // All dimensions and offsets are bounded by the fixed 4 MiB graph arena.
    uint32_t words[10] = {static_cast<uint32_t>(tensor->type)};
    for (int i = 0; i < 4; ++i) {
        words[i + 1] = static_cast<uint32_t>(tensor->ne[i]);
        words[i + 5] = static_cast<uint32_t>(tensor->nb[i]);
    }
    words[9] = static_cast<uint32_t>(tensor->view_offs);
    emit(words, sizeof(words));
}

void run_case(ggml_backend_t cpu, Slots & slots) {
    uint32_t header[5];
    read_exact(header, sizeof(header));
    const auto [slot, loop, start, tokens, reset] = header;
    if (slot >= slots.size() || loop < 1 || loop > 2 ||
        !((start == 0 && tokens == 2) || (start == 2 && tokens == 1)) ||
        reset != (start == 0 && loop == 1)) throw std::runtime_error("invalid case header");
    if (reset) slots[slot] = {};
    auto & history = slots[slot][loop - 1];
    if (history.position != start) throw std::runtime_error("unexpected continuation");

    ggml_context_ptr arena(ggml_init({4 * 1024 * 1024, nullptr, false}));
    if (!arena) throw std::runtime_error("arena allocation failed");
    auto * ctx = arena.get();
    const int steps = updates * tokens;
    const auto input = [&](int width) {
        auto * tensor = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, width, heads, steps, 1);
        read_exact(tensor->data, ggml_nbytes(tensor));
        return tensor;
    };
    auto * q = input(keys);
    auto * k = input(keys);
    auto * v = input(values);
    auto * gate = input(1);
    auto * beta = input(1);
    auto * state = ggml_new_tensor_4d(ctx, GGML_TYPE_F32, keys, values, heads, 1);
    std::memcpy(state->data, history.state.data(), ggml_nbytes(state));

    auto * packed = ggml_gated_delta_net_ext(ctx, q, k, v, gate, beta, state,
                                            nullptr, nullptr, nullptr, nullptr, false);
    if (packed->op != GGML_OP_GATED_DELTA_NET || !ggml_backend_supports_op(cpu, packed))
        throw std::runtime_error("CPU rejected rectangular GDN");
    const size_t stride = sizeof(float) * row;
    auto * output = ggml_view_4d(ctx, packed, values, heads, steps, 1,
                                 sizeof(float) * values, stride, stride * steps, 0);
    auto * next = ggml_view_4d(ctx, packed, keys, values, heads, 1,
                               state->nb[1], state->nb[2], state->nb[3], stride * steps);
    auto * selected = ggml_view_4d(ctx, output, values, heads, tokens, 1,
                                   output->nb[1], updates * stride, output->nb[3], (updates - 1) * stride);
    auto * carry = ggml_new_tensor_2d(ctx, GGML_TYPE_F32, state_size, 1);
    auto * compact = ggml_cont_2d(ctx, selected, row, tokens);
    auto * graph = ggml_new_graph_custom(ctx, 32, false);
    ggml_build_forward_expand(graph, ggml_cpy(ctx, next, carry));
    ggml_build_forward_expand(graph, compact);
    if (!(packed->flags & GGML_TENSOR_FLAG_COMPUTE) ||
        ggml_backend_graph_compute(cpu, graph) != GGML_STATUS_SUCCESS)
        throw std::runtime_error("CPU graph did not complete");

    if (std::memcmp(carry->data, next->data, ggml_nbytes(next)) != 0)
        throw std::runtime_error("state copy diverged");
    std::memcpy(history.state.data(), carry->data, ggml_nbytes(carry));
    history.position += tokens;
    std::fprintf(stderr, "%s %s slot=%u loop=%u start=%u tokens=%u reset=%u completed\n",
                 ggml_backend_name(cpu), ggml_op_name(packed->op), slot, loop, start, tokens, reset);
    for (const auto * tensor : {q, k, v, gate, beta, state, packed, output, next, selected}) describe(tensor);
    emit(packed->data, ggml_nbytes(packed));
    emit(compact->data, ggml_nbytes(compact));
}
}

int main() try {
    ggml_backend_ptr cpu(ggml_backend_cpu_init());
    if (!cpu || !ggml_backend_is_cpu(cpu.get())) throw std::runtime_error("CPU backend unavailable");
    ggml_backend_cpu_set_n_threads(cpu.get(), 1);
    Slots slots;
    for (int i = 0; i < 16; ++i) run_case(cpu.get(), slots);
    if (std::fgetc(stdin) != EOF || std::ferror(stdin)) throw std::runtime_error("invalid end of fixture");
    return std::fflush(stdout) == 0 ? 0 : 1;
} catch (const std::exception & error) {
    std::fprintf(stderr, "Dory GDN: %s\n", error.what());
    return 1;
}
