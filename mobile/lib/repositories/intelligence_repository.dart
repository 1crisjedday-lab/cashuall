import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../core/errors/api_exception.dart';
import '../core/network/api_client.dart';
import '../core/storage/local_database.dart';
import '../models/intelligence_models.dart';

class IntelligenceRepository {
  final ApiClient _client = ApiClient.instance;
  final LocalDatabase _localDb = LocalDatabase.instance;

  Future<DashboardModel> getDashboard() async {
    try {
      final res = await _client.dio.get('/dashboard');
      return DashboardModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<List<PredictionModel>> getPredictions({bool generate = false}) async {
    try {
      final res = generate
          ? await _client.dio.post('/predictions/generate')
          : await _client.dio.get('/predictions');
      return (res.data as List<dynamic>)
          .map((e) => PredictionModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<List<NotificationModel>> listNotifications() async {
    try {
      final res = await _client.dio.get('/notifications');
      return (res.data as List<dynamic>)
          .map((e) => NotificationModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> markNotificationRead(int id) async {
    try {
      await _client.dio.post('/notifications/$id/read');
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> markAllNotificationsRead() async {
    try {
      await _client.dio.post('/notifications/read-all');
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<List<ChatMessageModel>> getConversationMessages(
      int conversationId) async {
    try {
      final res = await _client.dio
          .get('/assistant/conversations/$conversationId/messages');
      return (res.data as List<dynamic>)
          .map((e) => ChatMessageModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<
      ({
        int conversationId,
        ChatMessageModel userMessage,
        ChatMessageModel assistantMessage,
        String mode,
        List<String> suggestedQuestions,
      })> sendChatMessage(String message, {int? conversationId}) async {
    try {
      final res = await _client.dio.post('/assistant/chat', data: {
        'message': message,
        if (conversationId != null) 'conversation_id': conversationId,
      });
      return (
        conversationId: res.data['conversation_id'] as int,
        userMessage: ChatMessageModel.fromJson(
            res.data['user_message'] as Map<String, dynamic>),
        assistantMessage: ChatMessageModel.fromJson(
            res.data['assistant_message'] as Map<String, dynamic>),
        mode: res.data['mode'] as String? ?? 'unknown',
        suggestedQuestions:
            (res.data['suggested_questions'] as List<dynamic>? ?? [])
                .cast<String>(),
      );
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<InvoiceInterpretModel> interpretInvoiceText(String ocrText) async {
    try {
      final res = await _client.dio.post(
        '/invoices/interpret-text',
        data: {'ocr_text': ocrText},
      );
      return InvoiceInterpretModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<InvoiceInterpretModel> interpretInvoiceImage(
    Uint8List imageBytes, {
    String filename = 'factura.jpg',
  }) async {
    try {
      final formData = FormData.fromMap({
        'file': MultipartFile.fromBytes(imageBytes, filename: filename),
      });
      final res = await _client.dio.post(
        '/invoices/interpret-image',
        data: formData,
        options: Options(contentType: 'multipart/form-data'),
      );
      return InvoiceInterpretModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<ReportsSummaryModel> getReportsSummary(
      {String period = 'weekly'}) async {
    try {
      final res = await _client.dio.get(
        '/reports/summary',
        queryParameters: {'period': period},
      );
      return ReportsSummaryModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<String> downloadInventoryCsv() async {
    try {
      final res =
          await _client.dio.get<String>('/reports/export/inventory.csv');
      return res.data ?? '';
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<({int applied, int duplicates, int conflicts, int errors})>
      syncPendingOperations() async {
    final pending = await _localDb.getPendingOperations();
    if (pending.isEmpty) {
      return (applied: 0, duplicates: 0, conflicts: 0, errors: 0);
    }

    final payloadOps = pending.map((op) {
      return {
        'client_operation_id': op['client_operation_id'],
        'operation_type': op['operation_type'],
        'payload': jsonDecode(op['payload_json'] as String),
        'client_timestamp': op['client_timestamp'],
        if (op['expected_product_updated_at'] != null)
          'expected_product_updated_at': op['expected_product_updated_at'],
      };
    }).toList();

    try {
      final res = await _client.dio.post('/sync/batch', data: {
        'operations': payloadOps,
      });
      final results = res.data['results'] as List<dynamic>;
      int applied = 0, duplicates = 0, conflicts = 0, errors = 0;

      for (final r in results) {
        final id = r['client_operation_id'] as String;
        final status = r['status'] as String;
        final msg = r['message'] as String? ?? '';
        if (status == 'applied') {
          applied++;
          await _localDb.removeOperation(id);
        } else if (status == 'duplicate') {
          duplicates++;
          await _localDb.removeOperation(id);
        } else if (status == 'conflict') {
          conflicts++;
          await _localDb.markOperationStatus(id, 'conflict', errorMessage: msg);
        } else {
          errors++;
          await _localDb.markOperationStatus(id, 'error', errorMessage: msg);
        }
      }

      final snapshot = (res.data['products_snapshot'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      if (snapshot.isNotEmpty) {
        await _localDb.cacheProducts(snapshot);
      }

      return (
        applied: applied,
        duplicates: duplicates,
        conflicts: conflicts,
        errors: errors,
      );
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }
}
