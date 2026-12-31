cmake_minimum_required(VERSION 3.20)
project(dory_wllama_cpu LANGUAGES C CXX)
if(NOT EMSCRIPTEN OR NOT CMAKE_SYSTEM_PROCESSOR MATCHES "wasm")
    message(FATAL_ERROR "Use the pinned emcmake wasm32 toolchain")
endif()
# Version from the verified archive, independent of any parent repository.
set(ENV{GIT_CEILING_DIRECTORIES} "${CMAKE_CURRENT_SOURCE_DIR}")
set(BUILD_SHARED_LIBS OFF)
set(GGML_NATIVE OFF)
set(GGML_OPENMP OFF)
set(GGML_CCACHE OFF)
set(GGML_CPU_REPACK OFF)
set(GGML_BLAS OFF)
set(GGML_WEBGPU OFF)
set(GGML_RPC OFF)
set(GGML_WASM_SINGLE_FILE OFF)
add_compile_options(-msimd128 -pthread -fwasm-exceptions)
add_subdirectory(llama.cpp/ggml ggml EXCLUDE_FROM_ALL)
add_executable(wllama cpp/action.cpp)
target_compile_features(wllama PRIVATE cxx_std_17)
target_compile_definitions(wllama PRIVATE LIBLLAMA_VERSION="b0-c7a2009")
target_link_libraries(wllama PRIVATE ggml-cpu ggml-base)
# Match 4.1.0's non-modular worker and JSPI ABI, without a model filesystem or RPC.
target_link_options(wllama PRIVATE
    --no-entry -pthread -msimd128 -fwasm-exceptions -sJSPI
    "-sJSPI_EXPORTS=['wllama_start','wllama_action']"
    -sEXPORTED_FUNCTIONS=_wllama_malloc,_wllama_start,_wllama_action,_wllama_exit
    -sEXPORTED_RUNTIME_METHODS=ccall,cwrap,HEAPU8,ENV,wasmMemory
    -sEXPORT_ES6=0 -sMODULARIZE=0 -sFILESYSTEM=0 -sNO_EXIT_RUNTIME=1
    -sINITIAL_MEMORY=64MB -sMAXIMUM_MEMORY=128MB -sALLOW_MEMORY_GROWTH=1
    -sSTACK_SIZE=5MB -sIMPORTED_MEMORY=1 -sPTHREAD_POOL_SIZE=0)
