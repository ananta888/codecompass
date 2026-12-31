// One translation unit against ROOT's existing static CPU libraries.
// Length-prefixed stdin/stdout stands in for the worker's WASM heap copies.
#include "action.cpp"

int main() {
    if (!std::strstr(wllama_start(), "\"protocol\":\"dgdn-v1\"")) return 1;
    for (int i = 0; i < 16; ++i) {
        uint32_t size;
        if (std::fread(&size, 4, 1, stdin) != 1) return 2;
        auto * input = wllama_malloc(size, 0);
        if (!input) return 3;
        if (std::fread(input, 1, size, stdin) != size) return 4;
        const auto * output = wllama_action("dory_gdn", input);
        if (!output) return wllama_malloc(size, 0) ? 5 : 6;
        std::memcpy(&size, input, 4);
        if (size > 886000 || std::fwrite(&size, 4, 1, stdout) != 1 ||
            std::fwrite(output, 1, size, stdout) != size) return 7;
    }
    if (wllama_malloc(envelope + frame_size(1), 0)) return 8;
    wllama_exit();
    return std::fgetc(stdin) == EOF ? 0 : 9;
}
