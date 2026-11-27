import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/storage/local_database.dart';
import '../models/intelligence_models.dart';
import '../models/inventory_models.dart';
import '../models/transaction_models.dart';
import '../repositories/intelligence_repository.dart';
import '../repositories/inventory_repository.dart';
import '../repositories/transaction_repository.dart';

final inventoryRepositoryProvider = Provider((_) => InventoryRepository());
final transactionRepositoryProvider = Provider((_) => TransactionRepository());
final intelligenceRepositoryProvider = Provider((_) => IntelligenceRepository());

// --- Conectividad y Sincronización Offline ---
final connectivityProvider = StreamProvider<bool>((ref) async* {
  final conn = Connectivity();
  final initial = await conn.checkConnectivity();
  yield !initial.contains(ConnectivityResult.none);
  await for (final results in conn.onConnectivityChanged) {
    yield !results.contains(ConnectivityResult.none);
  }
});

final pendingOperationsCountProvider = FutureProvider<int>((ref) async {
  final ops = await LocalDatabase.instance.getPendingOperations();
  return ops.length;
});

// --- Dashboard ---
final dashboardProvider = FutureProvider<DashboardModel>((ref) async {
  return ref.watch(intelligenceRepositoryProvider).getDashboard();
});

// --- Inventario ---
class InventoryFilter {
  final String search;
  final int? categoryId;
  final bool lowStockOnly;

  const InventoryFilter({
    this.search = '',
    this.categoryId,
    this.lowStockOnly = false,
  });

  @override
  bool operator ==(Object other) =>
      other is InventoryFilter &&
      other.search == search &&
      other.categoryId == categoryId &&
      other.lowStockOnly == lowStockOnly;

  @override
  int get hashCode => Object.hash(search, categoryId, lowStockOnly);
}

final inventoryFilterProvider =
    StateProvider<InventoryFilter>((ref) => const InventoryFilter());

final categoriesProvider = FutureProvider<List<CategoryModel>>((ref) async {
  return ref.watch(inventoryRepositoryProvider).listCategories();
});

final productsProvider =
    FutureProvider<({List<ProductModel> products, bool fromCache})>((ref) async {
  final filter = ref.watch(inventoryFilterProvider);
  return ref.watch(inventoryRepositoryProvider).listProducts(
        search: filter.search.isEmpty ? null : filter.search,
        categoryId: filter.categoryId,
        lowStockOnly: filter.lowStockOnly,
      );
});

final movementsProvider =
    FutureProvider.family<List<InventoryMovementModel>, int?>((ref, productId) {
  return ref.watch(inventoryRepositoryProvider).listMovements(productId: productId);
});

// --- Ventas y Compras ---
final salesListProvider = FutureProvider<List<SaleModel>>((ref) async {
  return ref.watch(transactionRepositoryProvider).listSales();
});

final purchasesListProvider = FutureProvider<List<PurchaseModel>>((ref) async {
  return ref.watch(transactionRepositoryProvider).listPurchases();
});

// --- Predicciones, Notificaciones y Reportes ---
final predictionsProvider = FutureProvider<List<PredictionModel>>((ref) async {
  return ref.watch(intelligenceRepositoryProvider).getPredictions();
});

final notificationsProvider = FutureProvider<List<NotificationModel>>((ref) async {
  return ref.watch(intelligenceRepositoryProvider).listNotifications();
});

final reportsPeriodProvider = StateProvider<String>((ref) => 'weekly');

final reportsSummaryProvider = FutureProvider<ReportsSummaryModel>((ref) async {
  final period = ref.watch(reportsPeriodProvider);
  return ref.watch(intelligenceRepositoryProvider).getReportsSummary(period: period);
});

