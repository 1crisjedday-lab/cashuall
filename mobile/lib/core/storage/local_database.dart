import 'dart:convert';

class LocalDatabase {
  LocalDatabase._();

  static final LocalDatabase instance = LocalDatabase._();

  final List<Map<String, dynamic>> _products = [];
  final List<Map<String, dynamic>> _pendingOps = [];

  Future<void> cacheProducts(List<Map<String, dynamic>> products) async {
    _products
      ..clear()
      ..addAll(products.map((e) => Map<String, dynamic>.from(e)));
  }

  Future<List<Map<String, dynamic>>> getCachedProducts() async {
    return List<Map<String, dynamic>>.from(_products);
  }

  Future<void> adjustLocalProductStock(int productId, int delta) async {
    for (final item in _products) {
      if (item['id'] == productId) {
        item['stock_quantity'] = (item['stock_quantity'] as int? ?? 0) + delta;
      }
    }
  }

  Future<void> enqueueOperation({
    required String clientOperationId,
    required String operationType,
    required Map<String, dynamic> payload,
    String? expectedProductUpdatedAt,
  }) async {
    final record = {
      'client_operation_id': clientOperationId,
      'operation_type': operationType,
      'payload_json': jsonEncode(payload),
      'client_timestamp': DateTime.now().toUtc().toIso8601String(),
      'expected_product_updated_at': expectedProductUpdatedAt,
      'status': 'pending',
      'error_message': null,
    };
    _pendingOps.removeWhere(
      (e) => e['client_operation_id'] == clientOperationId,
    );
    _pendingOps.add(record);
  }

  Future<List<Map<String, dynamic>>> getPendingOperations() async {
    final pending = _pendingOps
        .where(
          (e) => const {'pending', 'conflict', 'error'}.contains(e['status']),
        )
        .map((e) => Map<String, dynamic>.from(e))
        .toList();
    pending.sort(
      (a, b) => (a['client_timestamp'] as String? ?? '').compareTo(
        b['client_timestamp'] as String? ?? '',
      ),
    );
    return pending;
  }

  Future<void> removeOperation(String clientOperationId) async {
    _pendingOps.removeWhere(
      (e) => e['client_operation_id'] == clientOperationId,
    );
  }

  Future<void> markOperationStatus(
    String clientOperationId,
    String status, {
    String? errorMessage,
  }) async {
    for (final op in _pendingOps) {
      if (op['client_operation_id'] == clientOperationId) {
        op['status'] = status;
        op['error_message'] = errorMessage;
      }
    }
  }

  Future<void> clearAll() async {
    _products.clear();
    _pendingOps.clear();
  }
}
