import 'package:dio/dio.dart';
import 'package:uuid/uuid.dart';

import '../core/errors/api_exception.dart';
import '../core/network/api_client.dart';
import '../core/storage/local_database.dart';
import '../models/transaction_models.dart';

class TransactionRepository {
  final ApiClient _client = ApiClient.instance;
  final LocalDatabase _localDb = LocalDatabase.instance;
  final Uuid _uuid = const Uuid();

  Future<List<SaleModel>> listSales() async {
    try {
      final res = await _client.dio.get('/sales');
      return (res.data as List<dynamic>)
          .map((e) => SaleModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<({bool queuedOffline, SaleModel? sale})> registerSale({
    required List<Map<String, dynamic>> items,
    String paymentMethod = 'efectivo',
    String? notes,
  }) async {
    final opId = _uuid.v4();
    final payload = {
      'items': items,
      'payment_method': paymentMethod,
      if (notes != null && notes.isNotEmpty) 'notes': notes,
      'client_operation_id': opId,
    };

    try {
      final res = await _client.dio.post('/sales', data: payload);
      return (
        queuedOffline: false,
        sale: SaleModel.fromJson(res.data as Map<String, dynamic>),
      );
    } on DioException catch (e) {
      final apiErr = ApiException.fromDioError(e);
      if (apiErr.code == 'network_error') {
        await _localDb.enqueueOperation(
          clientOperationId: opId,
          operationType: 'sale',
          payload: payload,
        );
        for (final item in items) {
          await _localDb.adjustLocalProductStock(
            item['product_id'] as int,
            -(item['quantity'] as int),
          );
        }
        return (queuedOffline: true, sale: null);
      }
      throw apiErr;
    }
  }

  Future<List<PurchaseModel>> listPurchases() async {
    try {
      final res = await _client.dio.get('/purchases');
      return (res.data as List<dynamic>)
          .map((e) => PurchaseModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<({bool queuedOffline, PurchaseModel? purchase})> registerPurchase({
    required List<Map<String, dynamic>> items,
    String? supplierName,
    String? invoiceNumber,
    String source = 'manual',
    String? notes,
  }) async {
    final opId = _uuid.v4();
    final payload = {
      'items': items,
      if (supplierName != null && supplierName.isNotEmpty) 'supplier_name': supplierName,
      if (invoiceNumber != null && invoiceNumber.isNotEmpty)
        'invoice_number': invoiceNumber,
      'source': source,
      if (notes != null && notes.isNotEmpty) 'notes': notes,
      'client_operation_id': opId,
    };

    try {
      final res = await _client.dio.post('/purchases', data: payload);
      return (
        queuedOffline: false,
        purchase: PurchaseModel.fromJson(res.data as Map<String, dynamic>),
      );
    } on DioException catch (e) {
      final apiErr = ApiException.fromDioError(e);
      if (apiErr.code == 'network_error') {
        await _localDb.enqueueOperation(
          clientOperationId: opId,
          operationType: 'purchase',
          payload: payload,
        );
        for (final item in items) {
          await _localDb.adjustLocalProductStock(
            item['product_id'] as int,
            item['quantity'] as int,
          );
        }
        return (queuedOffline: true, purchase: null);
      }
      throw apiErr;
    }
  }
}

