from flask import Blueprint, request, jsonify
from models.fcn_params import FCNParams
from services.sensitivity import (
    advanced_delta_analysis, 
    advanced_vega_analysis,
    calculate_correlation_sensitivity,
    prepare_sensitivity_data_for_frontend
)

sensitivity_bp = Blueprint('sensitivity', __name__)

@sensitivity_bp.route('/delta', methods=['POST'])
def delta_sensitivity():
    """执行Delta敏感性分析"""
    try:
        data = request.get_json()
        
        # 创建参数对象
        params = FCNParams(data)
        
        # 获取分析参数
        price_multipliers = data.get('price_multipliers', [1.0, 0.9, 0.85, 0.8, 0.75, 0.7])
        num_paths = data.get('num_paths', 5000)
        seed = data.get('seed', 42)
        
        # 执行Delta分析
        delta_results = advanced_delta_analysis(
            params, 
            price_multipliers=price_multipliers,
            num_paths=num_paths,
            seed=seed
        )
        
        return jsonify({
            'success': True,
            'analysis_type': 'delta',
            'results': delta_results
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@sensitivity_bp.route('/vega', methods=['POST'])
def vega_sensitivity():
    """执行Vega敏感性分析"""
    try:
        data = request.get_json()
        
        # 创建参数对象
        params = FCNParams(data)
        
        # 获取分析参数
        price_multipliers = data.get('price_multipliers', [1.0, 0.9, 0.85, 0.8, 0.75, 0.7])
        vol_perturbation = data.get('vol_perturbation', 0.05)
        num_paths = data.get('num_paths', 5000)
        seed = data.get('seed', 42)
        
        # 执行Vega分析
        vega_results = advanced_vega_analysis(
            params,
            price_multipliers=price_multipliers,
            vol_perturbation=vol_perturbation,
            num_paths=num_paths,
            seed=seed
        )
        
        return jsonify({
            'success': True,
            'analysis_type': 'vega',
            'results': vega_results
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@sensitivity_bp.route('/correlation', methods=['POST'])
def correlation_sensitivity():
    """执行相关性敏感性分析"""
    try:
        data = request.get_json()
        
        # 创建参数对象
        params = FCNParams(data)
        
        # 获取分析参数
        correlation_multipliers = data.get('correlation_multipliers', [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5])
        num_paths = data.get('num_paths', 5000)
        seed = data.get('seed', 42)
        
        # 执行相关性分析
        corr_results = calculate_correlation_sensitivity(
            params,
            correlation_multipliers=correlation_multipliers,
            num_paths=num_paths,
            seed=seed
        )
        
        return jsonify({
            'success': True,
            'analysis_type': 'correlation',
            'results': corr_results
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@sensitivity_bp.route('/all', methods=['POST'])
def all_sensitivity_analysis():
    """执行所有敏感性分析"""
    try:
        data = request.get_json()
        print(f"收到敏感性分析请求: {data.keys()}")
        
        # 创建参数对象
        params = FCNParams(data)
        print(f"参数对象创建成功，标的资产: {params.underlyings}")
        
        # 获取分析参数
        price_multipliers = data.get('price_multipliers', [1.0, 0.9, 0.85, 0.8, 0.75, 0.7])
        vol_perturbation = data.get('vol_perturbation', 0.05)
        correlation_multipliers = data.get('correlation_multipliers', [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4, 1.5])
        num_paths = data.get('num_paths', 5000)
        seed = data.get('seed', 42)
        
        print(f"分析参数: paths={num_paths}, seed={seed}")
        
        # 执行所有分析
        print("开始Delta分析...")
        delta_results = advanced_delta_analysis(
            params, 
            price_multipliers=price_multipliers,
            num_paths=num_paths,
            seed=seed
        )
        print(f"Delta分析完成: {list(delta_results.keys())}")
        
        print("开始Vega分析...")
        vega_results = advanced_vega_analysis(
            params,
            price_multipliers=price_multipliers,
            vol_perturbation=vol_perturbation,
            num_paths=num_paths,
            seed=seed
        )
        print(f"Vega分析完成: {list(vega_results.keys())}")
        
        print("开始相关性分析...")
        corr_results = calculate_correlation_sensitivity(
            params,
            correlation_multipliers=correlation_multipliers,
            num_paths=num_paths,
            seed=seed
        )
        print("相关性分析完成")
        
        # 准备前端数据
        print("准备前端数据...")
        sensitivity_data = prepare_sensitivity_data_for_frontend(
            delta_results, vega_results, corr_results, params
        )
        print(f"前端数据准备完成: {list(sensitivity_data.keys())}")
        
        return jsonify({
            'success': True,
            'sensitivity_data': sensitivity_data
        })
    
    except Exception as e:
        print(f"敏感性分析错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500