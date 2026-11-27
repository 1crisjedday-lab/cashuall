import 'package:flutter/foundation.dart';

class AppConfig {
  AppConfig._();

  static const String appName = 'Inventario IA';
  static const String defaultCurrency = 'S/';

  static const String _envApiBaseUrl = String.fromEnvironment('API_BASE_URL');

  /// En Flutter Web/Chrome apunta a http://localhost:8000/api/v1.
  /// En emulador Android apunta a http://10.0.2.2:8000/api/v1.
  /// Para dispositivo físico: --dart-define=API_BASE_URL=http://192.168.x.x:8000/api/v1
  static String get apiBaseUrl {
    if (_envApiBaseUrl.isNotEmpty) return _envApiBaseUrl;
    if (kIsWeb) return 'http://localhost:8000/api/v1';
    return 'http://10.0.2.2:8000/api/v1';
  }

  static const Duration connectTimeout = Duration(seconds: 15);
  static const Duration receiveTimeout = Duration(seconds: 30);
}
