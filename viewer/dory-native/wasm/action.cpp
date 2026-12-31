// Test-only wllama ABI. One worker owns one 16-call session and no model.
#include "gdn.hpp"
#include "glue.hpp"
#include <memory>

namespace {
constexpr size_t envelope = 24; // magic, version, 8-byte ID, raw tag and length
constexpr size_t frame_size(unsigned tokens) {
    return 20 + tokens * dory::updates * dory::heads * (2*dory::keys + dory::values + 2) * sizeof(float);
}
constexpr size_t record_size(unsigned tokens) {
    return 400 + (dory::state_size + tokens * (dory::updates + 1) * dory::row) * sizeof(float);
}

struct Session {
    ggml_backend_ptr cpu{ggml_backend_cpu_init()};
    dory::Slots slots;
    size_t index = 0;
    bool pending = false;
    std::vector<char> input;
    glue_outbuf output;

    void compute() {
        // Check the whole envelope before entering upstream's unchecked glue reader.
        constexpr unsigned roles[] = {0, 1, 2, 0, 0, 1, 2, 0};
        constexpr unsigned starts[] = {0, 0, 0, 2, 0, 2, 2, 2};
        const auto start = starts[index / 2];
        const unsigned tokens = start ? 1 : 2;
        const uint32_t coords[] = {roles[index / 2], uint32_t(index % 2 + 1), start,
                                   tokens, uint32_t(!start && index % 2 == 0)};
        const uint32_t raw[] = {GLUE_DTYPE_RAW, uint32_t(frame_size(tokens))};
        if (input.size() != envelope + frame_size(tokens) ||
            std::memcmp(input.data() + 16, raw, sizeof(raw)) ||
            std::memcmp(input.data() + envelope, coords, sizeof(coords)))
            throw std::runtime_error("invalid GDN frame");
        glue_msg_gdn_req request;
        glue_inbuf in(input.data());
        request.handler.deserialize(in);
        glue_msg_gdn_res response;
        auto & frame = request.frame.buf;
        auto & record = response.record.buf;
        record.reserve(record_size(tokens));
        size_t pos = 0;
        auto read = [&](void * dst, size_t n) {
            if (n > frame.size() - pos) throw std::runtime_error("short input");
            std::memcpy(dst, frame.data() + pos, n);
            pos += n;
        };
        auto emit = [&](const void * data, size_t n) {
            if (n > record_size(tokens) - record.size()) throw std::runtime_error("long output");
            const auto * src = static_cast<const char *>(data);
            record.insert(record.end(), src, src + n);
        };
        response.event.value = dory::run_case(cpu.get(), slots, read, emit);
        if (pos != frame.size() || record.size() != record_size(tokens))
            throw std::runtime_error("GDN length mismatch");
        response.handler.serialize(output);
        const uint32_t size = output.data.size();
        std::memcpy(input.data(), &size, sizeof(size));
        ++index;
    }
};
std::unique_ptr<Session> session;
bool started = false;
}

extern "C" const char * wllama_start() try {
    if (!started) {
        started = true;
        session = std::make_unique<Session>();
        if (session->cpu && ggml_backend_is_cpu(session->cpu.get())) {
            ggml_backend_cpu_set_n_threads(session->cpu.get(), 1);
            return "{\"success\":true,\"version\":\"" LIBLLAMA_VERSION "\",\"protocol\":\"dgdn-v1\"}";
        }
    }
    session.reset();
    return "{\"error\":true}";
} catch (...) {
    session.reset();
    return "{\"error\":true}";
}

extern "C" char * wllama_malloc(size_t size, uint32_t) try {
    if (session && !session->pending && session->index < 16 &&
        (size == envelope + frame_size(1) || size == envelope + frame_size(2))) {
        session->input.resize(size);
        session->pending = true;
        return session->input.data();
    }
    session.reset();
    return nullptr;
} catch (...) {
    session.reset();
    return nullptr;
}

extern "C" const char * wllama_action(const char * name, const char * input) try {
    if (session && session->pending && input == session->input.data() &&
        name && std::strcmp(name, "dory_gdn") == 0) {
        session->pending = false;
        session->compute();
        return session->output.data.data();
    }
    session.reset();
    return nullptr;
} catch (...) {
    session.reset();
    return nullptr;
}

extern "C" const char * wllama_exit() {
    session.reset();
    return "{\"success\":true}";
}
