// This small check links only the already-built ggml-base archive.
#include "gguf.h"
#include "ggml.h"
#include <cassert>
#include <cstring>
int main() {
    ggml_context * ctx = nullptr;
    auto * g = gguf_init_from_file("tiny.gguf", {false, &ctx});
    assert(g && ctx && gguf_get_n_tensors(g) == 55);
    assert(!std::strcmp(gguf_get_val_str(g, gguf_find_key(g, "general.architecture")), "dory2"));
    assert(!std::strcmp(gguf_get_val_str(g, gguf_find_key(g, "dory2.layer_pattern")), "M*-"));
    assert(gguf_get_val_u32(g, gguf_find_key(g, "dory2.ssm.state_size")) == 64);
    assert(gguf_get_val_u32(g, gguf_find_key(g, "dory2.ssm.inner_size")) == 64);
    assert(gguf_get_val_u32(g, gguf_find_key(g, "dory2.ssm.time_step_rank")) == 2);
    auto * q = ggml_get_tensor(ctx, "blk.2.ffn_down.weight");
    assert(q && q->type == GGML_TYPE_Q4_K && q->ne[0] == 256 && q->ne[1] == 64);
    for (auto * t = ggml_get_first_tensor(ctx); t; t = ggml_get_next_tensor(ctx, t))
        assert(ggml_validate_row_data(t->type, t->data, ggml_nbytes(t)));
    gguf_free(g);
    ggml_free(ctx);
}
