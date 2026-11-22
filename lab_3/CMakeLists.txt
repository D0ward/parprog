cmake_minimum_required(VERSION 3.16)
project(lab3 LANGUAGES CXX)

# Default to an optimized build for timing experiments.
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

find_package(OpenMP REQUIRED COMPONENTS CXX)
option(LAB3_NATIVE "Optimize for the current CPU (GCC/Clang)" ON)

foreach(target IN ITEMS lab3_time lab3_parallel)
    add_executable(${target} ${target}.cpp gauss.hpp)
    target_compile_features(${target} PRIVATE cxx_std_17)
    set_target_properties(${target} PROPERTIES CXX_EXTENSIONS OFF)

    # Both versions include omp.h and call OpenMP runtime functions.
    target_link_libraries(${target} PRIVATE OpenMP::OpenMP_CXX)

    if(MSVC)
        target_compile_options(${target} PRIVATE /W4)
    elseif(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
        if(LAB3_NATIVE)
            target_compile_options(${target} PRIVATE -march=native)
        endif()
    endif()
endforeach()
