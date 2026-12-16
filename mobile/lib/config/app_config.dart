class AppConfig {
  AppConfig._();

  static const String appName = 'Inventario IA';
  static const String defaultCurrency = 'S/';

  static const String _envApiBaseUrl = String.fromEnvironment('API_BASE_URL');

  /// URL base del API para Flutter Web; configurable con:
  /// --dart-define=API_BASE_URL=https://mi-servidor:8000/api/v1
  static String get apiBaseUrl {
    if (_envApiBaseUrl.isNotEmpty) return _envApiBaseUrl;
    return 'http://localhost:8000/api/v1';
  }

  static const Duration connectTimeout = Duration(seconds: 15);
  static const Duration receiveTimeout = Duration(seconds: 30);
}
