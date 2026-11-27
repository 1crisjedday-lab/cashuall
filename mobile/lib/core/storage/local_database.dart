import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

class LocalDatabase {
  LocalDatabase._();

  static final LocalDatabase instance = LocalDatabase._();
  Database? _db;

  // Respaldo en memoria para Flutter Web (donde sqflite nativo no aplica)
  final List<Map<String, dynamic>> _webProducts = [];
  final List<Map<String, dynamic>> _webPendingOps = [];

  Future<Database> get database async {
    if (_db != null) return _db!;
    final dbPath = await getDatabasesPath();
    final path = p.join(dbPath, 'inventario_ia_local.db');
    _db = await openDatabase(
      path,
      version: 1,
      onCreate: (db, version) async {
        await db.execute('''
          CREATE TABLE cached_products (
            id INTEGER PRIMARY KEY,
            business_id INTEGER NOT NULL,
            category_id INTEGER,
            category_name TEXT,
            name TEXT NOT NULL,
            description TEXT,
            barcode TEXT,
            purchase_price REAL NOT NULL,
            sale_price REAL NOT NULL,
            stock_quantity INTEGER NOT NULL,
            min_stock INTEGER NOT NULL,
            unit TEXT NOT NULL,
            is_active INTEGER NOT NULL,
            is_synthetic INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
          )
        ''');

        await db.execute('''
          CREATE TABLE cached_categories (
            id INTEGER PRIMARY KEY,
            business_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            color_hex TEXT NOT NULL
          )
        ''');

        await db.execute('''
          CREATE TABLE pending_operations (
            client_operation_id TEXT PRIMARY KEY,
            operation_type TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            client_timestamp TEXT NOT NULL,
            expected_product_updated_at TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            error_message TEXT
          )
        ''');
      },
    );
    return _db!;
  }

  Future<void> cacheProducts(List<Map<String, dynamic>> products) async {
    if (kIsWeb) {
      _webProducts
        ..clear()
        ..addAll(products.map((e) => Map<String, dynamic>.from(e)));
      return;
    }
    final db = await database;
    final batch = db.batch();
    batch.delete('cached_products');
    for (final item in products) {
      batch.insert(
        'cached_products',
        {
          'id': item['id'],
          'business_id': item['business_id'] ?? 0,
          'category_id': item['category_id'],
          'category_name': item['category_name'],
          'name': item['name'],
          'description': item['description'],
          'barcode': item['barcode'],
          'purchase_price': (item['purchase_price'] as num).toDouble(),
          'sale_price': (item['sale_price'] as num).toDouble(),
          'stock_quantity': item['stock_quantity'],
          'min_stock': item['min_stock'],
          'unit': item['unit'] ?? 'unidad',
          'is_active': (item['is_active'] == true || item['is_active'] == 1) ? 1 : 0,
          'is_synthetic': (item['is_synthetic'] == true || item['is_synthetic'] == 1) ? 1 : 0,
          'updated_at': item['updated_at'] ?? DateTime.now().toUtc().toIso8601String(),
        },
        conflictAlgorithm: ConflictAlgorithm.replace,
      );
    }
    await batch.commit(noResult: true);
  }

  Future<List<Map<String, dynamic>>> getCachedProducts() async {
    if (kIsWeb) {
      return List<Map<String, dynamic>>.from(_webProducts);
    }
    final db = await database;
    return db.query('cached_products', where: 'is_active = 1', orderBy: 'name ASC');
  }

  Future<void> adjustLocalProductStock(int productId, int delta) async {
    if (kIsWeb) {
      for (final item in _webProducts) {
        if (item['id'] == productId) {
          item['stock_quantity'] = (item['stock_quantity'] as int? ?? 0) + delta;
        }
      }
      return;
    }
    final db = await database;
    await db.rawUpdate(
      'UPDATE cached_products SET stock_quantity = stock_quantity + ? WHERE id = ?',
      [delta, productId],
    );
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
    };
    if (kIsWeb) {
      _webPendingOps.removeWhere((e) => e['client_operation_id'] == clientOperationId);
      _webPendingOps.add(record);
      return;
    }
    final db = await database;
    await db.insert(
      'pending_operations',
      record,
      conflictAlgorithm: ConflictAlgorithm.replace,
    );
  }

  Future<List<Map<String, dynamic>>> getPendingOperations() async {
    if (kIsWeb) {
      return List<Map<String, dynamic>>.from(_webPendingOps);
    }
    final db = await database;
    return db.query(
      'pending_operations',
      where: "status IN ('pending', 'conflict', 'error')",
      orderBy: 'client_timestamp ASC',
    );
  }

  Future<void> removeOperation(String clientOperationId) async {
    if (kIsWeb) {
      _webPendingOps.removeWhere((e) => e['client_operation_id'] == clientOperationId);
      return;
    }
    final db = await database;
    await db.delete(
      'pending_operations',
      where: 'client_operation_id = ?',
      whereArgs: [clientOperationId],
    );
  }

  Future<void> markOperationStatus(
    String clientOperationId,
    String status, {
    String? errorMessage,
  }) async {
    if (kIsWeb) {
      for (final op in _webPendingOps) {
        if (op['client_operation_id'] == clientOperationId) {
          op['status'] = status;
          op['error_message'] = errorMessage;
        }
      }
      return;
    }
    final db = await database;
    await db.update(
      'pending_operations',
      {'status': status, 'error_message': errorMessage},
      where: 'client_operation_id = ?',
      whereArgs: [clientOperationId],
    );
  }

  Future<void> clearAll() async {
    if (kIsWeb) {
      _webProducts.clear();
      _webPendingOps.clear();
      return;
    }
    final db = await database;
    await db.delete('cached_products');
    await db.delete('cached_categories');
    await db.delete('pending_operations');
  }
}
