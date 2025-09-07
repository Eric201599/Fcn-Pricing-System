import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os
from config import Config

class FCNParams:
    def __init__(self, params_dict=None):
        if params_dict:
            self.load_from_dict(params_dict)
        else:
            self.set_defaults()
    
    def set_defaults(self):
        """设置默认参数"""
        # 标的资产信息
        self.underlyings = ['HOOD', 'NVDA', 'NVO']
        self.init_prices = {
            'HOOD': 48.8992,
            'NVDA': 114.3923, 
            'NVO': 69.1575
        }
        
        # 关键价格水平 (占初始价的百分比)
        self.strike_pct = 0.80    # 行权价 (80%)
        self.ko_pct = 0.95        # 敲出价 (95%)
        self.ki_pct = 0.70        # 敲入价 (70%)
        
        # 计算绝对价格水平
        self.update_price_levels()
        
        # 产品时间参数
        self.issue_date = datetime(2025, 5, 16)
        self.maturity_date = datetime(2025, 11, 19)
        self.trading_days = self._generate_trading_days()
        
        # 观察日设置
        self.observation_period_end_dates = [
            datetime(2025, 6, 16),
            datetime(2025, 7, 16),
            datetime(2025, 8, 18),
            datetime(2025, 9, 16),
            datetime(2025, 10, 16),
            datetime(2025, 11, 17)  # 估值日
        ]
        
        # 票息参数
        self.coupon_rate = 0.0305 * 12  # 年化票息率3.05%
        
        # 市场参数
        self.risk_free_rate = 0.05   # 无风险利率5%
        self.div_yields = {          # 股息率
            'HOOD': 0.00,
            'NVDA': 0.0004,
            'NVO': 0.012
        }
        
        # 波动率参数
        self.volatilities = {
            'HOOD': 0.6442,
            'NVDA': 0.3992,
            'NVO': 0.4691
        }
        
        # 相关性矩阵
        corr_matrix_input = params_dict.get('corr_matrix', np.eye(len(self.underlyings)))
        # 确保相关性矩阵是numpy数组
        if isinstance(corr_matrix_input, list):
            self.corr_matrix = np.array(corr_matrix_input)
        elif hasattr(corr_matrix_input, 'tolist'):
            # 已经是numpy数组
            self.corr_matrix = corr_matrix_input
        else:
            # 默认单位矩阵
            self.corr_matrix = np.eye(len(self.underlyings))
        
        # 蒙特卡洛参数
        self.num_paths = params_dict.get('num_paths', Config.DEFAULT_NUM_PATHS)
        self.num_steps = len(self.trading_days) - 1
    
    def load_from_dict(self, params_dict):
        """从字典加载参数"""
        # 处理标的资产数据 - 支持前端对象数组格式
        underlyings_data = params_dict.get('underlyings', [])
        
        if underlyings_data and isinstance(underlyings_data[0], dict):
            # 前端发送的是对象数组格式
            self.underlyings = [item['symbol'] for item in underlyings_data if item.get('symbol')]
            
            # 提取初始价格
            self.init_prices = {}
            for item in underlyings_data:
                if item.get('symbol') and item.get('init_price') is not None:
                    self.init_prices[item['symbol']] = item['init_price']
            
            # 提取波动率（用户输入）
            user_volatilities = {}
            for item in underlyings_data:
                if item.get('symbol') and item.get('volatility') is not None:
                    user_volatilities[item['symbol']] = item['volatility']
            
            # 提取股息率（用户输入）
            user_div_yields = {}
            for item in underlyings_data:
                if item.get('symbol') and item.get('div_yield') is not None:
                    user_div_yields[item['symbol']] = item['div_yield']
                    
        else:
            # 后端格式或字符串数组格式
            self.underlyings = params_dict.get('underlyings', ['HOOD', 'NVDA', 'NVO'])
            self.init_prices = params_dict.get('init_prices', {})
            user_volatilities = params_dict.get('volatilities', {})
            user_div_yields = params_dict.get('div_yields', {})
        
        # 如果初始价格为空，使用默认值
        if not self.init_prices:
            for symbol in self.underlyings:
                self.init_prices[symbol] = 100.0
        
        # 百分比参数
        self.strike_pct = params_dict.get('strike_pct', 0.80)
        self.ko_pct = params_dict.get('ko_pct', 0.95)
        self.ki_pct = params_dict.get('ki_pct', 0.70)
        
        # 更新绝对价格水平
        self.update_price_levels()
        
        # 日期参数 - 支持多种格式
        issue_date_str = params_dict.get('issue_date', '2025-05-16')
        maturity_date_str = params_dict.get('maturity_date', '2025-11-19')
        
        # 处理不同的日期格式
        if isinstance(issue_date_str, dict) and '_d' in issue_date_str:
            # moment对象格式 {"_d": "2025-05-16T00:00:00.000Z"}
            issue_date_str = issue_date_str['_d'][:10]  # 提取日期部分
        elif isinstance(issue_date_str, str) and 'T' in issue_date_str:
            # ISO格式
            issue_date_str = issue_date_str[:10]
            
        if isinstance(maturity_date_str, dict) and '_d' in maturity_date_str:
            # moment对象格式
            maturity_date_str = maturity_date_str['_d'][:10]
        elif isinstance(maturity_date_str, str) and 'T' in maturity_date_str:
            # ISO格式
            maturity_date_str = maturity_date_str[:10]
        
        self.issue_date = datetime.strptime(issue_date_str, '%Y-%m-%d')
        self.maturity_date = datetime.strptime(maturity_date_str, '%Y-%m-%d')
        self.trading_days = self._generate_trading_days()
        
        # 观察日设置
        obs_dates = params_dict.get('observation_dates', [])
        if obs_dates:
            self.observation_period_end_dates = [datetime.strptime(date, '%Y-%m-%d') for date in obs_dates]
        else:
            # 默认每月16日 - 修复逻辑
            self.observation_period_end_dates = []
            current_date = self.issue_date
            
            # 从发行日的下个月开始，每月16日作为观察日
            if current_date.day <= 16:
                # 如果发行日在16日之前，当月16日作为第一个观察日
                first_obs = datetime(current_date.year, current_date.month, 16)
            else:
                # 如果发行日在16日之后，下月16日作为第一个观察日
                if current_date.month == 12:
                    first_obs = datetime(current_date.year + 1, 1, 16)
                else:
                    first_obs = datetime(current_date.year, current_date.month + 1, 16)
            
            obs_date = first_obs
            while obs_date <= self.maturity_date:
                if obs_date > self.issue_date:  # 确保观察日在发行日之后
                    self.observation_period_end_dates.append(obs_date)
                
                # 移动到下个月的16日
                if obs_date.month == 12:
                    obs_date = datetime(obs_date.year + 1, 1, 16)
                else:
                    obs_date = datetime(obs_date.year, obs_date.month + 1, 16)
        
        # 市场参数
        self.coupon_rate = params_dict.get('coupon_rate', 0.0305* 12) 
        self.risk_free_rate = params_dict.get('risk_free_rate', 0.05)
        
        # 波动率 - 实现优先级逻辑：用户输入 > 市场数据 > 默认值
        self.volatilities = {}
        for symbol in self.underlyings:
            if symbol in user_volatilities and user_volatilities[symbol] is not None and user_volatilities[symbol] > 0:
                # 优先使用用户输入的波动率
                self.volatilities[symbol] = user_volatilities[symbol]
            else:
                # 尝试获取隐含波动率
                try:
                    from services.data_fetcher import fetch_iv_from_barchart
                    implied_vol = fetch_iv_from_barchart(symbol, params_dict.get('maturity_date'))
                    if implied_vol and implied_vol > 0:
                        self.volatilities[symbol] = implied_vol
                    else:
                        # 使用默认值
                        self.volatilities[symbol] = 0.4
                except Exception:
                    # 如果获取失败，使用默认值
                    self.volatilities[symbol] = 0.4
        
        # 股息率 - 实现优先级逻辑：用户输入 > 市场数据 > 默认值
        self.div_yields = {}
        for symbol in self.underlyings:
            if symbol in user_div_yields and user_div_yields[symbol] is not None and user_div_yields[symbol] >= 0:
                # 优先使用用户输入的股息率
                self.div_yields[symbol] = user_div_yields[symbol]
            else:
                # 尝试获取市场股息率数据
                try:
                    from services.data_fetcher import fetch_dividend_yields
                    market_divs = fetch_dividend_yields([symbol])
                    if market_divs and symbol in market_divs and market_divs[symbol] >= 0:
                        self.div_yields[symbol] = market_divs[symbol]
                    else:
                        # 使用默认值
                        self.div_yields[symbol] = 0.0
                except Exception:
                    # 如果获取失败，使用默认值
                    self.div_yields[symbol] = 0.0
        
        # 相关性矩阵
        self.corr_matrix = params_dict.get('corr_matrix', np.eye(len(self.underlyings)))
        
        # 蒙特卡洛参数
        self.num_paths = params_dict.get('num_paths', Config.DEFAULT_NUM_PATHS)
        self.num_steps = len(self.trading_days) - 1
    
    def to_dict(self):
        """将参数转换为字典格式"""
        return {
            'underlyings': self.underlyings,
            'init_prices': self.init_prices,
            'strike_prices': self.strike_prices,
            'strike_pct': self.strike_pct,
            'ko_prices': self.ko_prices,
            'ko_pct': self.ko_pct,
            'ki_prices': self.ki_prices,
            'ki_pct': self.ki_pct,
            'issue_date': self.issue_date.strftime('%Y-%m-%d'),
            'maturity_date': self.maturity_date.strftime('%Y-%m-%d'),
            'observation_dates': [date.strftime('%Y-%m-%d') for date in self.observation_period_end_dates],
            'coupon_rate': self.coupon_rate / 12,  # 转换为月利率
            'risk_free_rate': self.risk_free_rate,
            'div_yields': self.div_yields,
            'volatilities': self.volatilities,
            'corr_matrix': self.corr_matrix.tolist() if hasattr(self.corr_matrix, 'tolist') else self.corr_matrix,
            'num_paths': self.num_paths
        }
    
    def update_price_levels(self):
        """更新绝对价格水平"""
        self.strike_prices = {k: v * self.strike_pct for k, v in self.init_prices.items()}
        self.ko_prices = {k: v * self.ko_pct for k, v in self.init_prices.items()}
        self.ki_prices = {k: v * self.ki_pct for k, v in self.init_prices.items()}
    
    def _generate_trading_days(self):
        """生成交易日历"""
        # Create full date range
        all_days = pd.date_range(start=self.issue_date, end=self.maturity_date, freq='D')
        # Filter out weekends (Saturday and Sunday)
        trading_days = all_days[all_days.dayofweek < 5].to_pydatetime()
        return trading_days
    
    def get_day_fraction(self, start_date, end_date):
        """计算时间分数"""
        days = (end_date - start_date).days
        return days / 365.0
    
    def is_observation_day(self, date):
        """检查是否是观察日 - 使用月度观察日"""
        return date in self.observation_period_end_dates