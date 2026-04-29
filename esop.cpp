#include <iostream>
#include <string>
#include <chrono>
#include <vector>
#include <easy/esop/esop.hpp>
#include <easy/esop/constructors.hpp>
#include <kitty/kitty.hpp>

using namespace std::chrono;

int main(int argc, char* argv[]) {
    // 禁用 C++ IO 缓冲，加速与 Python 的管道通信
    std::ios_base::sync_with_stdio(false);
    std::cin.tie(NULL);

    // 确保接受了两个参数: 变量数 和 16进制真值表
    if (argc < 3) {
        std::cerr << "Usage: esop_calculator <n_vars> <hex_truth_table>" << std::endl;
        return -1;
    }

    int n_vars = std::stoi(argv[1]);
    std::string hex_str = argv[2];

    // 初始化动态真值表
    kitty::dynamic_truth_table tt(n_vars);
    kitty::create_from_hex_string(tt, hex_str);

    // === 开始高精度计时 ===
    auto start_time = high_resolution_clock::now();

    // 执行启发式最优 ESOP 综合
    auto esop_expr = easy::esop::esop_from_optimum_pkrm(tt); 

    // === 结束计时 ===
    auto end_time = high_resolution_clock::now();
    double duration = duration_cast<microseconds>(end_time - start_time).count() / 1e6; // 转换为秒

    // === 查表法计算 T-Cost 和 CX-Cost ===
    int t_cost_list[] = {0, 0, 7, 16, 24, 62, 80, 200, 216, 272, 392, 448, 504, 560, 616, 672, 728};
    int cx_cost_list[] = {0, 1, 6, 14, 20, 52, 68, 172, 184, 232, 336, 384, 432, 480, 528, 576, 624};
    
    int total_t_cost = 0;
    int total_cx_cost = 0;

    for (const auto& cube : esop_expr) {
        int num_literals = cube.num_literals(); // 该项包含的变量数 = 控制线数量
        if (num_literals < 17) {
            total_t_cost += t_cost_list[num_literals];
            total_cx_cost += cx_cost_list[num_literals];
        } else {
            total_t_cost += 728; // 兜底最大值
            total_cx_cost += 624; // 兜底最大值
        }
    }

    // 将结果以 "T代价,CX代价,耗时" 的格式传回给 Python
    std::cout << total_t_cost << "," << total_cx_cost << "," << duration << "\n";
}