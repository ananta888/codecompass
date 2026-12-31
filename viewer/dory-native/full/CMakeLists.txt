cmake_minimum_required(VERSION 3.20)
project(dory_full LANGUAGES C CXX)
option(DORY_GPU "Request the separately scheduled mixed backend" OFF)
set(ENV{GIT_CEILING_DIRECTORIES} "${CMAKE_CURRENT_SOURCE_DIR}")
set(LLAMA_BUILD_NUMBER 0)
set(LLAMA_BUILD_COMMIT c7a2009)
set(BUILD_SHARED_LIBS OFF)
foreach(key LLAMA_WASM_MEM64 LLAMA_BUILD_HTML LLAMA_WASM_SINGLE_FILE LLAMA_BUILD_COMMON LLAMA_BUILD_TESTS LLAMA_BUILD_TOOLS LLAMA_BUILD_SERVER
            LLAMA_BUILD_EXAMPLES LLAMA_BUILD_APP LLAMA_BUILD_MTMD LLAMA_OPENSSL
            GGML_NATIVE GGML_CCACHE GGML_OPENMP GGML_BLAS GGML_CPU_REPACK GGML_RPC
            GGML_METAL GGML_WASM_SINGLE_FILE)
    set(${key} OFF CACHE BOOL "" FORCE)
endforeach()
set(GGML_WEBGPU ${DORY_GPU} CACHE BOOL "" FORCE)
if(EMSCRIPTEN)
    add_compile_options(-msimd128 -pthread -fwasm-exceptions)
    if(DORY_GPU)
        set(GGML_WEBGPU_JSPI ON CACHE BOOL "" FORCE)
        set(EMDAWNWEBGPU_DIR "${CMAKE_CURRENT_SOURCE_DIR}/emdawnwebgpu_pkg" CACHE PATH "" FORCE)
    endif()
elseif(DORY_GPU)
    message(FATAL_ERROR "The reference target is CPU only")
endif()
add_subdirectory(llama.cpp EXCLUDE_FROM_ALL)
add_executable(dory bridge.cpp)
target_include_directories(dory PRIVATE llama.cpp/src llama.cpp/vendor)
target_link_libraries(dory PRIVATE llama ggml-cpu)
target_compile_features(dory PRIVATE cxx_std_17)
if(EMSCRIPTEN)
    target_link_options(dory PRIVATE --no-entry -pthread -msimd128 -fwasm-exceptions
      -sMODULARIZE=1 -sEXPORT_ES6=1 -sENVIRONMENT=worker -sPTHREAD_POOL_SIZE=0
      -sSTACK_SIZE=5MB -sINITIAL_MEMORY=128MB -sALLOW_MEMORY_GROWTH=1 -sMAXIMUM_MEMORY=4096MB
      -sABORTING_MALLOC=0 -sFORCE_FILESYSTEM=1 -lworkerfs.js
      -sEXPORTED_RUNTIME_METHODS=FS,WORKERFS,HEAPU8,UTF8ToString
      -sEXPORTED_FUNCTIONS=_dory_version,_dory_load,_dory_step,_dory_reset,_dory_close,_dory_error,_dory_report,_dory_length,_dory_piece,_dory_trace,_dory_count,_dory_prompt,_dory_tokens,_dory_logits,_dory_vocab)
    if(DORY_GPU)
        target_compile_definitions(dory PRIVATE DORY_GPU)
        target_link_options(dory PRIVATE -sJSPI "-sJSPI_EXPORTS=['dory_load','dory_step','dory_reset','dory_close']")
    endif()
    set_target_properties(dory PROPERTIES SUFFIX ".mjs")
else()
    target_sources(dory PRIVATE reference.cpp)
endif()
