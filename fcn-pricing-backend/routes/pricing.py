from flask import Blueprint, request, jsonify
from models.fcn_params import FCNParams
from services.monte_carlo import MonteCarloFCNPricer
import threading

pricing_bp = Blueprint('pricing', __name__)

# 存储计算任务的字典
calculation_tasks = {}

@pricing_bp.route('/calculate', methods=['POST'])
def calculate_fcn():
    """计算FCN理论价格"""
    try:
        # 获取请求数据
        data = request.get_json()
        
        # 创建参数对象 - 新的优先级逻辑会在FCNParams初始化时自动处理
        params = FCNParams(data)
        
        # 执行蒙特卡洛计算
        pricer = MonteCarloFCNPricer(params)
        
        # 定义进度回调函数
        def progress_callback(progress):
            # 这里可以实现WebSocket或SSE推送进度
            print(f"计算进度: {progress:.1f}%")
        
        prices = pricer.generate_paths(progress_callback)
        results = pricer.calculate_payoff(prices)
        analysis = pricer.analyze_results(results)
        
        # 生成可视化数据
        visualization_data = pricer.generate_visualization_data(prices, results, analysis)
        
        # 准备响应数据
        response = {
            'success': True,
            'result': {
                'theoretical_price': analysis['V0'],
                'scenario_probabilities': {
                    'knock_out': analysis['p_knock_out'],
                    'no_knock_in': analysis['p_no_knock_in'],
                    'knock_in_no_loss': analysis['p_knock_in_no_loss'],
                    'knock_in_loss': analysis['p_knock_in_loss']
                },
                'avg_holding_days': analysis['avg_holding_days'],
                'avg_coupon': analysis['avg_coupon']
            },
            'visualization': visualization_data,
            'parameters': params.to_dict()
        }
        
        return jsonify(response)
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

# 添加异步计算端点
@pricing_bp.route('/calculate/async', methods=['POST'])
def calculate_fcn_async():
    """异步计算FCN理论价格"""
    try:
        data = request.get_json()
        task_id = str(hash(str(data) + str(datetime.now())))
        
        # 创建新线程执行计算
        def calculation_task():
            try:
                params = FCNParams(data)
                pricer = MonteCarloFCNPricer(params)
                
                # 定义进度回调
                def progress_callback(progress):
                    calculation_tasks[task_id]['progress'] = progress
                
                prices = pricer.generate_paths(progress_callback)
                results = pricer.calculate_payoff(prices)
                analysis = pricer.analyze_results(results)
                visualization_data = pricer.generate_visualization_data(prices, results, analysis)
                
                calculation_tasks[task_id]['status'] = 'completed'
                calculation_tasks[task_id]['result'] = {
                    'theoretical_price': analysis['V0'],
                    'scenario_probabilities': {
                        'knock_out': analysis['p_knock_out'],
                        'no_knock_in': analysis['p_no_knock_in'],
                        'knock_in_no_loss': analysis['p_knock_in_no_loss'],
                        'knock_in_loss': analysis['p_knock_in_loss']
                    },
                    'avg_holding_days': analysis['avg_holding_days'],
                    'avg_coupon': analysis['avg_coupon']
                }
                calculation_tasks[task_id]['visualization'] = visualization_data
                
            except Exception as e:
                calculation_tasks[task_id]['status'] = 'error'
                calculation_tasks[task_id]['error'] = str(e)
        
        # 初始化任务状态
        calculation_tasks[task_id] = {
            'status': 'running',
            'progress': 0,
            'result': None,
            'visualization': None,
            'error': None
        }
        
        # 启动计算线程
        thread = threading.Thread(target=calculation_task)
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'success': True,
            'task_id': task_id,
            'message': '计算任务已开始'
        })
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@pricing_bp.route('/task/<task_id>', methods=['GET'])
def get_task_status(task_id):
    """获取计算任务状态"""
    if task_id not in calculation_tasks:
        return jsonify({
            'success': False,
            'error': '任务不存在'
        }), 404
    
    task = calculation_tasks[task_id]
    response = {
        'success': True,
        'task_id': task_id,
        'status': task['status'],
        'progress': task['progress']
    }
    
    if task['status'] == 'completed':
        response['result'] = task['result']
        response['visualization'] = task['visualization']
    elif task['status'] == 'error':
        response['error'] = task['error']
    else:
        response['message'] = '计算任务正在进行中'
    
    return jsonify(response)

@pricing_bp.route('/parameters/default', methods=['GET'])
def get_default_parameters():
    """获取默认参数"""
    try:
        params = FCNParams()  # 创建默认参数对象
        return jsonify({
            'success': True,
            'parameters': params.to_dict()
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500