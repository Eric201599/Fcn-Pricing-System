from flask import Blueprint, request, jsonify
from services.data_fetcher import get_market_data

data_bp = Blueprint('data', __name__)

@data_bp.route('/market', methods=['POST'])
def get_market_data_route():
    """获取市场数据"""
    try:
        data = request.get_json()
        symbols = data.get('symbols', [])
        expiration_date = data.get('expiration_date')
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        if not symbols:
            return jsonify({
                'success': False,
                'error': '未提供股票代码'
            }), 400
        
        if not expiration_date:
            return jsonify({
                'success': False,
                'error': '未提供到期日'
            }), 400
        
        # 获取市场数据
        result = get_market_data(symbols, expiration_date, start_date, end_date)
        
        return jsonify(result)
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500