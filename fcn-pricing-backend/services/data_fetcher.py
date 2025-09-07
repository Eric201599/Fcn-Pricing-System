import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import os
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import csv
import re
from config import Config

def fetch_historical_prices(symbols, start_date, end_date):
    """获取历史价格数据"""
    try:
        data = yf.download(symbols, start=start_date, end=end_date, progress=False)['Close']
        return data
    except Exception as e:
        print(f"获取历史价格数据时出错: {e}")
        return None

def calculate_correlation_matrix(price_data):
    """计算相关性矩阵"""
    try:
        returns = price_data.pct_change().dropna()
        corr_matrix = returns.corr()
        return corr_matrix
    except Exception as e:
        print(f"计算相关性矩阵时出错: {e}")
        return None

def fetch_current_prices(symbols):
    """获取当前价格"""
    try:
        data = yf.download(symbols, period="1d", progress=False)['Close']
        latest_prices = data.iloc[-1].to_dict()
        return latest_prices
    except Exception as e:
        print(f"获取当前价格时出错: {e}")
        return None

def fetch_iv_from_barchart(symbols=None, expiration_date="2025-11-21"):
    """
    从Barchart获取隐含波动率数据
    
    Args:
        symbols: 股票代码列表，默认为['HOOD', 'NVDA', 'NVO']
        expiration_date: 期权到期日，格式为YYYY-MM-DD
    
    Returns:
        dict: {symbol: iv_value} 格式的字典
    """
    if symbols is None:
        symbols = ['HOOD', 'NVDA', 'NVO']
    
    # 默认波动率值（作为备用）
    default_volatilities = {
        'HOOD': 0.6442,
        'NVDA': 0.3992,
        'NVO': 0.4691
    }
    
    result = {}
    
    # 浏览器配置
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
    
    driver = None
    
    try:
        # 启动浏览器
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )
        
        for symbol in symbols:
            try:
                # 构造目标URL
                url = f"https://www.barchart.com/stocks/quotes/{symbol}/options?expiration={expiration_date}-m"
                print(f"正在获取 {symbol} 的隐含波动率...")
                
                driver.get(url)
                
                # 等待页面加载
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                # 尝试提取IV值
                iv_value = None
                
                # 方法1: 尝试通过XPath定位
                try:
                    iv_element = driver.find_element(
                        By.XPATH, '//div[@data-ng-show="averageVolatility"]//strong'
                    )
                    iv_text = iv_element.text.strip('%')
                    iv_value = float(iv_text) / 100  # 转换为小数形式
                except:
                    pass
                
                # 方法2: 如果方法1失败，尝试正则匹配
                if iv_value is None:
                    html_content = driver.page_source
                    match = re.search(r'Implied\s*Volatility\s*\(ATM\)\s*[:\s]*(\d+\.\d+)%', html_content)
                    if match:
                        iv_value = float(match.group(1)) / 100
                    else:
                        # 尝试提取任何百分比数值
                        matches = re.findall(r'(\d+\.\d+)%', html_content)
                        if matches:
                            # 取最大的数值（通常是波动率）
                            max_value = max(matches, key=float)
                            iv_value = float(max_value) / 100
                
                if iv_value is not None:
                    result[symbol] = iv_value
                    print(f"成功获取 {symbol} 隐含波动率: {iv_value:.4f}")
                else:
                    print(f"未找到 {symbol} 的波动率数据，使用默认值")
                    result[symbol] = default_volatilities.get(symbol, 0.4)
                
                # 添加延迟避免被封
                time.sleep(2)
                
            except Exception as e:
                print(f"获取 {symbol} 数据时出错: {str(e)}，使用默认值")
                result[symbol] = default_volatilities.get(symbol, 0.4)
    
    except Exception as e:
        print(f"初始化浏览器时出错: {str(e)}，返回默认值")
        for symbol in symbols:
            result[symbol] = default_volatilities.get(symbol, 0.4)
    
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass
    
    return result

def fetch_dividend_yields(symbols):
    """获取股息率数据"""
    # 这里可以使用yfinance或其他数据源获取股息率
    # 目前先返回模拟数据
    div_yields = {
        'HOOD': 0.00,
        'NVDA': 0.0004,
        'NVO': 0.012
    }
    
    result = {}
    for symbol in symbols:
        result[symbol] = div_yields.get(symbol, 0.0)
    
    return result

def get_market_data(symbols, expiration_date, start_date=None, end_date=None):
    """获取所有必要的市场数据"""
    if start_date is None:
        start_date = Config.DEFAULT_HISTORICAL_START
    if end_date is None:
        end_date = Config.DEFAULT_HISTORICAL_END
    
    result = {
        'success': True,
        'data': {}
    }
    
    try:
        # 获取当前价格
        current_prices = fetch_current_prices(symbols)
        result['data']['current_prices'] = current_prices
        
        # 获取历史价格和相关性
        historical_prices = fetch_historical_prices(symbols, start_date, end_date)
        if historical_prices is not None:
            result['data']['historical_prices'] = historical_prices.to_dict()
            
            # 计算相关性矩阵
            corr_matrix = calculate_correlation_matrix(historical_prices)
            if corr_matrix is not None:
                result['data']['correlation_matrix'] = corr_matrix.to_dict()
        
        # 获取波动率数据
        volatilities = {}
        for symbol in symbols:
            iv = fetch_iv_from_barchart(symbol, expiration_date)
            volatilities[symbol] = iv
        result['data']['volatilities'] = volatilities
        
        # 获取股息率数据
        div_yields = fetch_dividend_yields(symbols)
        result['data']['dividend_yields'] = div_yields
        
    except Exception as e:
        result['success'] = False
        result['error'] = str(e)
    
    return result