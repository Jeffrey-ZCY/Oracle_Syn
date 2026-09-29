cmake_minimum_required(VERSION 3.5.1)
project(my_esop_test LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Use the bundled easy library.
set(EASY_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../easy" CACHE PATH "Path to the easy source directory")
option(EASY_EXAMPLES "Build easy examples" OFF)
option(EASY_TEST "Build easy tests" OFF)
option(EASY_EXPERIMENTS "Build easy experiments" OFF)
add_subdirectory("${EASY_ROOT}" easy_build_dir)

# 编译你的代码
add_executable(ESOP esop.cpp)

# 链接 easy 库 (同时会自动链接 fmt, json, kitty 等底层依赖)
target_link_libraries(ESOP PUBLIC easy kitty json lorina)

# 记住在 Windows 64位下添加这个宏，防止之前的指针报错复发
target_compile_definitions(ESOP PRIVATE NT64)

