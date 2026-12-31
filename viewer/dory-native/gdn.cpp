#include "gdn.hpp"

void read_exact(void * data, size_t size) {
    if (std::fread(data, 1, size, stdin) != size) throw std::runtime_error("short fixture");
}

void emit(const void * data, size_t size) {
    if (std::fwrite(data, 1, size, stdout) != size) throw std::runtime_error("result write failed");
}

int main() try {
    ggml_backend_ptr cpu(ggml_backend_cpu_init());
    if (!cpu || !ggml_backend_is_cpu(cpu.get())) throw std::runtime_error("CPU backend unavailable");
    ggml_backend_cpu_set_n_threads(cpu.get(), 1);
    dory::Slots slots;
    for (int i = 0; i < 16; ++i) {
        auto event = dory::run_case(cpu.get(), slots, read_exact, emit);
        std::fprintf(stderr, "%s\n", event.c_str());
    }
    if (std::fgetc(stdin) != EOF || std::ferror(stdin)) throw std::runtime_error("invalid end of fixture");
    return std::fflush(stdout) == 0 ? 0 : 1;
} catch (const std::exception & error) {
    std::fprintf(stderr, "Dory GDN: %s\n", error.what());
    return 1;
}
