import os

class Config:
    """应用配置"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-key-for-fcn-pricing'
    
    # 代理设置
    PROXY = os.environ.get('PROXY') or 'http://127.0.0.1:4780'
    
    # 数据存储设置
    DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
    
    # 默认蒙特卡洛参数
    DEFAULT_NUM_PATHS = 10000
    DEFAULT_NUM_PATHS_SENSITIVITY = 5000
    
    # 默认日期范围
    DEFAULT_HISTORICAL_START = '2022-09-01'
    DEFAULT_HISTORICAL_END = '2025-08-30'