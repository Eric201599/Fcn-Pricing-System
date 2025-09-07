import numpy as np
import matplotlib.pyplot as plt
from models.fcn_params import FCNParams
from services.monte_carlo import MonteCarloFCNPricer

def calculate_delta_at_price_levels(base_params, asset, price_multipliers, perturbation=0.01, num_paths=5000, seed=42):
    """
    计算特定资产在不同价格水平下的Delta值
    
    参数:
    base_params: 基准参数对象
    asset: 要分析的资产名称
    price_multipliers: 价格乘数列表
    perturbation: 价格扰动比例
    num_paths: 蒙特卡洛路径数
    seed: 随机种子
    
    返回:
    包含价格水平和对应Delta值的字典
    """
    if seed is not None:
        np.random.seed(seed)
    
    deltas = {}
    price_levels = []
    delta_values = []
    
    # 获取基准初始价格
    base_price = base_params.init_prices[asset]
    
    for multiplier in price_multipliers:
        # 计算当前价格水平
        current_price = base_price * multiplier
        price_levels.append(current_price)
        
        # 创建参数副本并修改当前资产价格
        params_up = FCNParams(base_params.to_dict())
        params_up.init_prices[asset] = current_price * (1 + perturbation)
        # 保持障碍价格不变（不随初始价格变化）
        params_up.strike_prices = base_params.strike_prices.copy()
        params_up.ko_prices = base_params.ko_prices.copy()
        params_up.ki_prices = base_params.ki_prices.copy()
        params_up.num_paths = num_paths
        
        params_down = FCNParams(base_params.to_dict())
        params_down.init_prices[asset] = current_price * (1 - perturbation)
        # 保持障碍价格不变
        params_down.strike_prices = base_params.strike_prices.copy()
        params_down.ko_prices = base_params.ko_prices.copy()
        params_down.ki_prices = base_params.ki_prices.copy()
        params_down.num_paths = num_paths
        
        # 计算价格扰动后的V0
        pricer_up = MonteCarloFCNPricer(params_up)
        prices_up = pricer_up.generate_paths()
        results_up = pricer_up.calculate_payoff(prices_up)
        v0_up = pricer_up.calculate_v0(results_up)
        
        pricer_down = MonteCarloFCNPricer(params_down)
        prices_down = pricer_down.generate_paths()
        results_down = pricer_down.calculate_payoff(prices_down)
        v0_down = pricer_down.calculate_v0(results_down)
        
        # 计算Delta (中心差分法)
        price_change = current_price * 2 * perturbation
        delta = (v0_up - v0_down) / price_change
        delta_values.append(delta)
    
    deltas['price_levels'] = price_levels
    deltas['delta_values'] = delta_values
    deltas['asset'] = asset
    
    return deltas

def calculate_vega_at_price_levels(base_params, asset, price_multipliers, vol_perturbation=0.05, num_paths=5000, seed=42):
    """
    计算特定资产在不同价格水平下的Vega值
    
    参数:
    base_params: 基准参数对象
    asset: 要分析的资产名称
    price_multipliers: 价格乘数列表
    vol_perturbation: 波动率扰动值
    num_paths: 蒙特卡洛路径数
    seed: 随机种子
    
    返回:
    包含价格水平和对应Vega值的字典
    """
    if seed is not None:
        np.random.seed(seed)
    
    vegas = {}
    price_levels = []
    vega_values = []
    
    # 获取基准初始价格和波动率
    base_price = base_params.init_prices[asset]
    base_vol = base_params.volatilities[asset]
    
    for multiplier in price_multipliers:
        # 计算当前价格水平
        current_price = base_price * multiplier
        price_levels.append(current_price)
        
        # 创建参数副本并修改当前资产价格
        params_vol_up = FCNParams(base_params.to_dict())
        params_vol_up.init_prices[asset] = current_price
        # 保持障碍价格不变（不随初始价格变化）
        params_vol_up.strike_prices = base_params.strike_prices.copy()
        params_vol_up.ko_prices = base_params.ko_prices.copy()
        params_vol_up.ki_prices = base_params.ki_prices.copy()
        # 增加所有资产的波动率
        for a in params_vol_up.volatilities:
            params_vol_up.volatilities[a] = base_params.volatilities[a] + vol_perturbation
        params_vol_up.num_paths = num_paths
        
        params_vol_down = FCNParams(base_params.to_dict())
        params_vol_down.init_prices[asset] = current_price
        # 保持障碍价格不变
        params_vol_down.strike_prices = base_params.strike_prices.copy()
        params_vol_down.ko_prices = base_params.ko_prices.copy()
        params_vol_down.ki_prices = base_params.ki_prices.copy()
        # 减少所有资产的波动率（确保不为负）
        for a in params_vol_down.volatilities:
            params_vol_down.volatilities[a] = max(0.01, base_params.volatilities[a] - vol_perturbation)
        params_vol_down.num_paths = num_paths
        
        # 计算波动率扰动后的V0
        pricer_vol_up = MonteCarloFCNPricer(params_vol_up)
        prices_vol_up = pricer_vol_up.generate_paths()
        results_vol_up = pricer_vol_up.calculate_payoff(prices_vol_up)
        v0_vol_up = pricer_vol_up.calculate_v0(results_vol_up)
        
        pricer_vol_down = MonteCarloFCNPricer(params_vol_down)
        prices_vol_down = pricer_vol_down.generate_paths()
        results_vol_down = pricer_vol_down.calculate_payoff(prices_vol_down)
        v0_vol_down = pricer_vol_down.calculate_v0(results_vol_down)
        
        # 计算Vega (波动率变化1个百分点时V0的变化)
        vega = (v0_vol_up - v0_vol_down) / (2 * vol_perturbation * 100)  # 乘以100转换为百分比
        vega_values.append(vega)
    
    vegas['price_levels'] = price_levels
    vegas['vega_values'] = vega_values
    vegas['asset'] = asset
    
    return vegas

def calculate_correlation_sensitivity(params, correlation_multipliers, num_paths=5000, seed=42):
    """计算相关性敏感性分析"""
    # 设置随机种子
    if seed is not None:
        np.random.seed(seed)
    
    # 更新参数中的路径数
    original_num_paths = params.num_paths
    params.num_paths = num_paths
    
    results = {}
    base_corr_matrix = params.corr_matrix
    
    # 确保base_corr_matrix是numpy数组
    if isinstance(base_corr_matrix, list):
        base_corr_matrix = np.array(base_corr_matrix)
    elif not hasattr(base_corr_matrix, 'shape'):
        # 如果不是数组类型，创建单位矩阵
        base_corr_matrix = np.eye(len(params.underlyings))
    
    for multiplier in correlation_multipliers:
        # 现在可以安全地进行数组乘法
        current_corr_matrix = base_corr_matrix * multiplier
        
        # 确保对角线为1（相关性矩阵的要求）
        np.fill_diagonal(current_corr_matrix, 1.0)
        
        # 更新参数
        params.corr_matrix = current_corr_matrix
        
        # 使用正确的类执行蒙特卡洛模拟
        from services.monte_carlo import MonteCarloFCNPricer
        pricer = MonteCarloFCNPricer(params)
        prices = pricer.generate_paths()
        payoff_results = pricer.calculate_payoff(prices)
        fcn_price = pricer.calculate_v0(payoff_results)
        
        results[f"corr_{multiplier}"] = {
            'multiplier': multiplier,
            'fcn_price': fcn_price,
            'correlation_matrix': current_corr_matrix.tolist()
        }
    
    # 恢复原始相关性矩阵和路径数
    params.corr_matrix = base_corr_matrix
    params.num_paths = original_num_paths
    return results

def advanced_delta_analysis(base_params, price_multipliers=None, num_paths=5000, seed=42):
    """
    执行高级Delta分析,计算所有资产在多个价格水平下的Delta
    
    参数:
    base_params: 基准参数对象
    price_multipliers: 价格乘数列表
    num_paths: 蒙特卡洛路径数
    seed: 随机种子
    
    返回:
    包含所有资产Delta分析结果的字典
    """
    if price_multipliers is None:
        price_multipliers = [1.0, 0.9, 0.85, 0.8, 0.75, 0.7]
    
    delta_results = {}
    
    for asset in base_params.underlyings:
        delta_results[asset] = calculate_delta_at_price_levels(
            base_params, asset, price_multipliers, num_paths=num_paths, seed=seed
        )
    
    return delta_results

def advanced_vega_analysis(base_params, price_multipliers=None, vol_perturbation=0.05, num_paths=5000, seed=42):
    """
    执行高级Vega分析，计算所有资产在多个价格水平下的Vega
    
    参数:
    base_params: 基准参数对象
    price_multipliers: 价格乘数列表
    vol_perturbation: 波动率扰动值
    num_paths: 蒙特卡洛路径数
    seed: 随机种子
    
    返回:
    包含所有资产Vega分析结果的字典
    """
    if price_multipliers is None:
        price_multipliers = [1.0, 0.9, 0.85, 0.8, 0.75, 0.7]
    
    vega_results = {}
    
    for asset in base_params.underlyings:
        vega_results[asset] = calculate_vega_at_price_levels(
            base_params, asset, price_multipliers, 
            vol_perturbation=vol_perturbation,
            num_paths=num_paths, seed=seed
        )
    
    return vega_results

def prepare_sensitivity_data_for_frontend(delta_results, vega_results, corr_results, base_params):
    """准备敏感性分析数据供前端使用"""
    # Delta数据
    delta_data = {}
    for asset, results in delta_results.items():
        base_price = base_params.init_prices[asset]
        price_pct = [p / base_price * 100 for p in results['price_levels']]
        delta_data[asset] = {
            'price_levels': price_pct,
            'delta_values': results['delta_values']
        }
    
    # Vega数据
    vega_data = {}
    for asset, results in vega_results.items():
        base_price = base_params.init_prices[asset]
        price_pct = [p / base_price * 100 for p in results['price_levels']]
        vega_data[asset] = {
            'price_levels': price_pct,
            'vega_values': results['vega_values']
        }
    
    # 相关性数据 - 修复数据格式
    correlation_levels = []
    v0_values = []
    
    # 从corr_results中提取数据
    for key, result in corr_results.items():
        if key.startswith('corr_'):
            correlation_levels.append(result['multiplier'])
            v0_values.append(result['fcn_price'])
    
    correlation_data = {
        'correlation_levels': correlation_levels,
        'v0_values': v0_values
    }
    
    return {
        'delta': delta_data,
        'vega': vega_data,
        'correlation': correlation_data
    }