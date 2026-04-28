cmake_minimum_required(VERSION 3.5.1)
project(my_esop_test LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# 告诉 CMake 到哪里去找 easy 库 (替换为你实际的 easy 根目录路径)
add_subdirectory("E:/research/ISCAS/easy" easy_build_dir)

# 编译你的代码
add_executable(ESOP esop.cpp)

# 链接 easy 库 (同时会自动链接 fmt, json, kitty 等底层依赖)
target_link_libraries(ESOP PUBLIC easy kitty json lorina)

# 记住在 Windows 64位下添加这个宏，防止之前的指针报错复发
target_compile_definitions(ESOP PRIVATE NT64)

# add_executable(esop_calculator run_esop.cpp)
# target_link_libraries(esop_calculator PUBLIC easy kitty json lorina)