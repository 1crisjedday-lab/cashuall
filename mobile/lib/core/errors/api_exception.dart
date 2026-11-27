import 'package:dio/dio.dart';

class ApiException implements Exception {
  final String message;
  final int? statusCode;
  final String? code;

  ApiException(this.message, {this.statusCode, this.code});

  factory ApiException.fromDioError(DioException error) {
    if (error.type == DioExceptionType.connectionTimeout ||
        error.type == DioExceptionType.receiveTimeout ||
        error.type == DioExceptionType.connectionError) {
      return ApiException(
        'No se pudo conectar con el servidor. Verifica tu conexión a internet.',
        code: 'network_error',
      );
    }

    final data = error.response?.data;
    if (data is Map<String, dynamic>) {
      final detail = data['detail']?.toString();
      final code = data['code']?.toString();
      return ApiException(
        detail ?? 'Ocurrió un error al comunicarse con el servidor.',
        statusCode: error.response?.statusCode,
        code: code,
      );
    }

    return ApiException(
      'Error inesperado (${error.response?.statusCode ?? 'sin código'}).',
      statusCode: error.response?.statusCode,
    );
  }

  @override
  String toString() => message;
}

