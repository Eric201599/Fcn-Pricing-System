from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from routes.pricing import pricing_bp
from routes.data import data_bp
from routes.sensitivity import sensitivity_bp

def create_app():
    """创建并配置Flask应用"""
    app = Flask(__name__)
    app.config.from_object(Config)
    
    # 启用跨域
    CORS(app)
    
    # 注册蓝图
    app.register_blueprint(pricing_bp, url_prefix='/api/pricing')
    app.register_blueprint(data_bp, url_prefix='/api/data')
    app.register_blueprint(sensitivity_bp, url_prefix='/api/sensitivity')
    
    # 健康检查端点
    @app.route('/health', methods=['GET'])
    def health_check():
        return jsonify({'status': 'healthy', 'message': 'FCN Pricing API is running'})
    
    # 错误处理
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500
    
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)