import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
import time
from models.fcn_params import FCNParams

class MonteCarloFCNPricer:
    def __init__(self, params):
        self.params = params
        self.L = np.linalg.cholesky(params.corr_matrix)  # Cholesky分解
    
    def generate_paths(self, progress_callback=None):
        """生成标的资产价格路径"""
        params = self.params
        dt = 1.0 / 252  # 假设一年有252个交易日
        
        # 初始化价格矩阵 [路径数, 时间步数, 资产数]
        prices = np.zeros((params.num_paths, len(params.trading_days), len(params.underlyings)))
        
        # 设置初始价格
        for i, asset in enumerate(params.underlyings):
            prices[:, 0, i] = params.init_prices[asset]
        
        # 生成随机路径
        total_steps = len(params.trading_days) - 1
        for step in range(1, len(params.trading_days)):
            # 生成独立随机变量
            Z = np.random.normal(0, 1, (params.num_paths, len(params.underlyings)))
            # 转换为相关变量
            Z_corr = Z @ self.L
            
            for i, asset in enumerate(params.underlyings):
                S_prev = prices[:, step-1, i]
                vol = params.volatilities[asset]
                q = params.div_yields[asset]
                r = params.risk_free_rate
                
                # GBM公式
                drift = (r - q - 0.5 * vol**2) * dt
                diffusion = vol * np.sqrt(dt) * Z_corr[:, i]
                
                prices[:, step, i] = S_prev * np.exp(drift + diffusion)
            
            # 报告进度
            if progress_callback and step % 10 == 0:
                progress = step / total_steps * 100
                progress_callback(progress)
        
        if progress_callback:
            progress_callback(100)
        
        return prices
    
    def calculate_payoff(self, prices):
        """计算每条路径的收益"""
        params = self.params
        num_days = len(params.trading_days)
        
        # 添加调试输出
        print(f"\n=== DEBUGGING PAYOFF CALCULATION ===")
        print(f"Number of paths: {params.num_paths}")
        print(f"Number of trading days: {num_days}")
        print(f"Observation dates: {[d.strftime('%Y-%m-%d') for d in params.observation_period_end_dates]}")
        print(f"KO prices: {params.ko_prices}")
        print(f"Initial prices: {params.init_prices}")
        print(f"KO percentage: {params.ko_pct}")
        print("\n")
        
        # 初始化结果数组
        payoffs = np.zeros(params.num_paths)
        knock_out_dates = np.full(params.num_paths, None)  # 敲出日期
        knock_in_flags = np.zeros(params.num_paths, dtype=bool)  # 敲入标志
        memory_flags = np.zeros((params.num_paths, len(params.underlyings)), dtype=bool)  # 记忆标志
        
        # 遍历每条路径
        for path in range(params.num_paths):
            knock_out_occurred = False
            knock_in_occurred = False
            
            # 遍历每个交易日
            for day_idx in range(num_days):
                current_date = params.trading_days[day_idx]
                current_prices = prices[path, day_idx, :]
                
                # 仅在观察日检查敲出条件
                if params.is_observation_day(current_date):
                    # 添加调试输出
                    if path < 5:  # 只输出前5条路径的调试信息
                        print(f"Path {path}, Date {current_date.strftime('%Y-%m-%d')}, Observation Day")
                        print(f"Current prices: {current_prices}")
                        print(f"KO prices: {[params.ko_prices[asset] for asset in params.underlyings]}")
                        print(f"Memory flags before: {memory_flags[path, :]}")
                    
                    # 记忆型敲出条件检查
                    for i, asset in enumerate(params.underlyings):
                        if not memory_flags[path, i] and current_prices[i] >= params.ko_prices[asset]:
                            memory_flags[path, i] = True
                            if path < 5:
                                print(f"Asset {asset} reached KO price! Current: {current_prices[i]:.4f}, KO: {params.ko_prices[asset]:.4f}")
                    
                    if path < 5:
                        print(f"Memory flags after: {memory_flags[path, :]}")
                        print(f"All memorized: {np.all(memory_flags[path, :])}")
                        print("---")
                    
                    # 如果所有标的都被记忆过，则发生敲出
                    if np.all(memory_flags[path, :]):
                        knock_out_occurred = True
                        knock_out_dates[path] = current_date
                        if path < 5:
                            print(f"KNOCKOUT OCCURRED for path {path} on {current_date.strftime('%Y-%m-%d')}!")
                        break
                
                # 检查敲入条件 (70%) - 每日检查
                if not knock_in_occurred:
                    for i, asset in enumerate(params.underlyings):
                        if current_prices[i] <= params.ki_prices[asset]:
                            knock_in_occurred = True
                            knock_in_flags[path] = True
                            # 敲入后不需要继续检查
                            break
            
            # 计算该路径的收益
            if knock_out_occurred:  # 敲出情景
                end_date = knock_out_dates[path]
                t = params.get_day_fraction(params.issue_date, end_date)
                coupon = 100 * params.coupon_rate * t
                payoffs[path] = 100 + coupon  # 本金 + 票息
            
            else:  # 未敲出情景
                final_prices = prices[path, -1, :]
                performances = final_prices / np.array(list(params.init_prices.values()))
                worst_performer_idx = np.argmin(performances)
                worst_performer_price = final_prices[worst_performer_idx]
                strike_price = list(params.strike_prices.values())[worst_performer_idx]
                
                if knock_in_flags[path]:  # 发生敲入
                    if worst_performer_price >= strike_price:  # 本金保护
                        t = params.get_day_fraction(params.issue_date, params.maturity_date)
                        coupon = 100 * params.coupon_rate * t
                        payoffs[path] = 100 + coupon
                    else:  # 损失情景
                        # 实物交割价值 = 本金 * (最终价格 / 行权价格)
                        payoffs[path] = 100 * (worst_performer_price / strike_price)
                else:  # 未敲入
                    t = params.get_day_fraction(params.issue_date, params.maturity_date)
                    coupon = 100 * params.coupon_rate * t
                    payoffs[path] = 100 + coupon
        
        # 贴现收益
        t_mat = params.get_day_fraction(params.issue_date, params.maturity_date)
        discount_factor = np.exp(-params.risk_free_rate * t_mat)
        discounted_payoffs = payoffs * discount_factor
        
        return {
            'prices': prices,
            'payoffs': payoffs,
            'discounted_payoffs': discounted_payoffs,
            'knock_out_dates': knock_out_dates,
            'knock_in_flags': knock_in_flags,
            'memory_flags': memory_flags
        }
    
    def calculate_v0(self, results):
        """计算理论价值V0"""
        return np.mean(results['discounted_payoffs'])
    
    def analyze_results(self, results):
        """分析模拟结果"""
        params = self.params
        
        # 计算情景概率
        knock_out_mask = np.array([d is not None for d in results['knock_out_dates']])
        knock_in_mask = results['knock_in_flags']
        no_knock_in_mask = ~results['knock_in_flags']
        
        # 敲出情景
        p_knock_out = np.mean(knock_out_mask)
        
        # 细分非敲出情景
        mask_knock_in_no_loss = knock_in_mask & ~knock_out_mask
        mask_knock_in_loss = knock_in_mask & ~knock_out_mask
        mask_no_knock_in = no_knock_in_mask & ~knock_out_mask
        
        # 检查敲入路径中的损失
        for i in range(len(results['payoffs'])):
            if mask_knock_in_loss[i]:
                if results['payoffs'][i] >= 100:  # 本金保护
                    mask_knock_in_loss[i] = False
                    mask_knock_in_no_loss[i] = True
                else:  # 损失
                    mask_knock_in_no_loss[i] = False
        
        p_knock_in_no_loss = np.mean(mask_knock_in_no_loss)
        p_knock_in_loss = np.mean(mask_knock_in_loss)
        p_no_knock_in = np.mean(mask_no_knock_in)
        
        # 计算持有期（日历日）
        holding_periods = []
        
        for i in range(params.num_paths):
            if results['knock_out_dates'][i] is not None:
                # 发生敲出
                end_date = results['knock_out_dates'][i]
                holding_days = (end_date - params.issue_date).days
            else:
                # 持有至到期
                holding_days = (params.maturity_date - params.issue_date).days
            holding_periods.append(holding_days)
        
        avg_holding_days = np.mean(holding_periods)
        
        # 计算票息支付
        coupons = np.zeros(params.num_paths)
        for i in range(params.num_paths):
            if results['knock_out_dates'][i] is not None:
                end_date = results['knock_out_dates'][i]
                t = params.get_day_fraction(params.issue_date, end_date)
                coupons[i] = 100 * params.coupon_rate * t
            else:
                t = params.get_day_fraction(params.issue_date, params.maturity_date)
                coupons[i] = 100 * params.coupon_rate * t
        
        avg_coupon = np.mean(coupons)
        
        return {
            'V0': self.calculate_v0(results),
            'p_knock_out': p_knock_out,
            'p_no_knock_in': p_no_knock_in,
            'p_knock_in_no_loss': p_knock_in_no_loss,
            'p_knock_in_loss': p_knock_in_loss,
            'avg_holding_days': avg_holding_days,
            'avg_coupon': avg_coupon,
            'holding_periods': holding_periods
        }
    
    def generate_visualization_data(self, prices, results, analysis, num_sample_paths=20):
        """生成可视化数据，用于前端展示"""
        # 样本价格路径数据
        sample_paths = {}
        for i, asset in enumerate(self.params.underlyings):
            sample_paths[asset] = {
                'dates': [date.strftime('%Y-%m-%d') for date in self.params.trading_days],
                'paths': []
            }
            
            # 添加样本路径
            for path_idx in range(min(num_sample_paths, self.params.num_paths)):
                sample_paths[asset]['paths'].append(
                    prices[path_idx, :, i].tolist()
                )
            
            # 添加关键价格水平
            sample_paths[asset]['levels'] = {
                'initial': self.params.init_prices[asset],
                'strike': self.params.strike_prices[asset],
                'ko': self.params.ko_prices[asset],
                'ki': self.params.ki_prices[asset]
            }
        
        # 观察日数据
        observation_days = [date.strftime('%Y-%m-%d') for date in self.params.observation_period_end_dates]
        
        # 持有期分布数据
        holding_periods = analysis['holding_periods']
        
        # 情景概率数据
        scenario_probabilities = {
            'labels': ['敲出', '未敲入', '敲入无损失', '敲入有损失'],
            'values': [
                analysis['p_knock_out'],
                analysis['p_no_knock_in'],
                analysis['p_knock_in_no_loss'],
                analysis['p_knock_in_loss']
            ],
            'colors': ['#4CAF50', '#2196F3', '#FFC107', '#F44336']
        }
        
        # 收益分布数据
        payoff_values = results['payoffs'].tolist()
        
        return {
            'sample_paths': sample_paths,
            'observation_days': observation_days,
            'holding_periods': holding_periods,
            'scenario_probabilities': scenario_probabilities,
            'payoff_distribution': payoff_values
        }