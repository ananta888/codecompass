// Offline native reference. Use only from the isolated stage, with a preverified file.
#include <initializer_list>
#include <cstdio>
#include <cstring>
#include <cstdint>
extern "C" {
int dory_load(int, int, int);
int dory_step(int, int);
int dory_reset(int);
void dory_close();
const char * dory_error();
const char * dory_report();
const float * dory_logits();
int dory_vocab();
const int32_t * dory_prompt();
int dory_tokens();
}
int main(int argc, char ** argv) {
    if (argc != 3 || (std::strcmp(argv[1], "tiny") && std::strcmp(argv[1], "verified")) ||
        std::strlen(argv[2]) != 1 || argv[2][0] < '1' || argv[2][0] > '4') return 2;
    const bool tiny = !std::strcmp(argv[1], "tiny");
    for (int estimate : {1, 0}) {
        if (dory_load(argv[2][0] - '0', tiny, estimate)) {
            std::fprintf(stderr, "%s\n", dory_error());
            return 3;
        }
        std::fprintf(stderr, "%s\n", dory_report());
    }
    for (int id : {0, 1, 2, 0}) {
        for (int i = 0; i < (tiny ? 2 : 32); ++i) {
            const int token = dory_step(id, i == 0);
            if (token < -1) { std::fprintf(stderr, "%s\n", dory_error()); return 4; }
            std::printf("{\"slot\":%d,\"step\":%d,\"token\":%d,\"prompt\":[", id, i, token);
            for (int k = 0; k < dory_tokens(); ++k) std::printf("%s%d", k ? "," : "", dory_prompt()[k]);
            std::printf("],\"logits\":[");
            if (tiny) for (int k = 0; k < dory_vocab(); ++k) std::printf("%s%.9g", k ? "," : "", dory_logits()[k]);
            std::puts("]}");
            if (token < 0) break;
        }
        if (dory_reset(id)) return 5;
    }
    dory_close();
}
