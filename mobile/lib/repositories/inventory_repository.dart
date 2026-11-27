import 'package:dio/dio.dart';
import 'package:uuid/uuid.dart';

import '../core/errors/api_exception.dart';
import '../core/network/api_client.dart';
import '../core/storage/local_database.dart';
import '../models/inventory_models.dart';

class InventoryRepository {
  final ApiClient _client = ApiClient.instance;
  final LocalDatabase _localDb = LocalDatabase.instance;
  final Uuid _uuid = const Uuid();

  Future<List<CategoryModel>> listCategories() async {
    try {
      final res = await _client.dio.get('/categories');
      return (res.data as List<dynamic>)
          .map((e) => CategoryModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<CategoryModel> createCategory(String name, {String? description}) async {
    try {
      final res = await _client.dio.post('/categories', data: {
        'name': name,
        'description': description,
      });
      return CategoryModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<({List<ProductModel> products, bool fromCache})> listProducts({
    String? search,
    int? categoryId,
    bool lowStockOnly = false,
  }) async {
    try {
      final res = await _client.dio.get('/products', queryParameters: {
        if (search != null && search.isNotEmpty) 'search': search,
        if (categoryId != null) 'category_id': categoryId,
        if (lowStockOnly) 'low_stock_only': true,
      });
      final items = (res.data['items'] as List<dynamic>)
          .map((e) => ProductModel.fromJson(e as Map<String, dynamic>))
          .toList();

      if (search == null && categoryId == null && !lowStockOnly) {
        await _localDb.cacheProducts(items.map((p) => p.toCacheMap()).toList());
      }
      return (products: items, fromCache: false);
    } on DioException catch (e) {
      final apiErr = ApiException.fromDioError(e);
      if (apiErr.code == 'network_error') {
        final cached = await _localDb.getCachedProducts();
        var items = cached.map((m) => ProductModel.fromJson(m)).toList();
        if (search != null && search.isNotEmpty) {
          final q = search.toLowerCase();
          items = items
              .where((p) =>
                  p.name.toLowerCase().contains(q) ||
                  (p.barcode?.toLowerCase().contains(q) ?? false))
              .toList();
        }
        if (categoryId != null) {
          items = items.where((p) => p.categoryId == categoryId).toList();
        }
        if (lowStockOnly) {
          items = items.where((p) => p.stockQuantity <= p.minStock).toList();
        }
        return (products: items, fromCache: true);
      }
      throw apiErr;
    }
  }

  Future<ProductModel?> lookupBarcode(String barcode) async {
    try {
      final res = await _client.dio.get('/products/barcode/$barcode');
      if (res.data['found'] == true && res.data['product'] != null) {
        return ProductModel.fromJson(res.data['product'] as Map<String, dynamic>);
      }
      return null;
    } on DioException catch (e) {
      final apiErr = ApiException.fromDioError(e);
      if (apiErr.code == 'network_error') {
        final cached = await _localDb.getCachedProducts();
        final match = cached.where((m) => m['barcode'] == barcode.trim()).toList();
        if (match.isNotEmpty) return ProductModel.fromJson(match.first);
        return null;
      }
      throw apiErr;
    }
  }

  Future<ProductModel> createProduct(Map<String, dynamic> payload) async {
    try {
      final res = await _client.dio.post('/products', data: payload);
      return ProductModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<ProductModel> updateProduct(int id, Map<String, dynamic> payload) async {
    try {
      final res = await _client.dio.patch('/products/$id', data: payload);
      return ProductModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> deactivateProduct(int id) async {
    try {
      await _client.dio.delete('/products/$id');
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<({bool queuedOffline, ProductModel? product})> adjustStock({
    required int productId,
    required int quantityDelta,
    required String reason,
  }) async {
    final opId = _uuid.v4();
    try {
      final res = await _client.dio.post('/products/$productId/adjust', data: {
        'quantity_delta': quantityDelta,
        'reason': reason,
        'client_operation_id': opId,
      });
      return (
        queuedOffline: false,
        product: ProductModel.fromJson(res.data as Map<String, dynamic>),
      );
    } on DioException catch (e) {
      final apiErr = ApiException.fromDioError(e);
      if (apiErr.code == 'network_error') {
        await _localDb.enqueueOperation(
          clientOperationId: opId,
          operationType: 'stock_adjustment',
          payload: {
            'product_id': productId,
            'quantity_delta': quantityDelta,
            'reason': reason,
          },
        );
        await _localDb.adjustLocalProductStock(productId, quantityDelta);
        return (queuedOffline: true, product: null);
      }
      throw apiErr;
    }
  }

  Future<List<InventoryMovementModel>> listMovements({int? productId}) async {
    try {
      final res = await _client.dio.get('/movements', queryParameters: {
        if (productId != null) 'product_id': productId,
      });
      return (res.data as List<dynamic>)
          .map((e) => InventoryMovementModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }
}

