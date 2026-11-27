import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../models/inventory_models.dart';
import '../../../providers/app_providers.dart';
import '../../../providers/auth_provider.dart';
import '../../../widgets/app_card.dart';
import '../../../widgets/empty_state_view.dart';
import '../../../widgets/offline_sync_banner.dart';

class InventoryScreen extends ConsumerStatefulWidget {
  const InventoryScreen({super.key});

  @override
  ConsumerState<InventoryScreen> createState() => _InventoryScreenState();
}

class _InventoryScreenState extends ConsumerState<InventoryScreen> {
  final _searchCtrl = TextEditingController();

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  void _showMovementsSheet(ProductModel product) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (ctx) => DraggableScrollableSheet(
        initialChildSize: 0.6,
        maxChildSize: 0.9,
        expand: false,
        builder: (_, scrollCtrl) => Consumer(
          builder: (_, ref, __) {
            final movAsync = ref.watch(movementsProvider(product.id));
            return Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    product.name,
                    style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                  ),
                  Text(
                    'Stock actual: ${product.stockQuantity} ${product.unit} • Mínimo: ${product.minStock}',
                    style: const TextStyle(color: AppTheme.textSecondary),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton.icon(
                          onPressed: () {
                            Navigator.pop(ctx);
                            context.push('/products/edit/${product.id}', extra: product);
                          },
                          icon: const Icon(Icons.edit_outlined),
                          label: const Text('Editar'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: FilledButton.icon(
                          onPressed: () {
                            Navigator.pop(ctx);
                            _showAdjustStockDialog(product);
                          },
                          icon: const Icon(Icons.tune_rounded),
                          label: const Text('Ajustar stock'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  const Text(
                    'Historial de movimientos',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 8),
                  Expanded(
                    child: movAsync.when(
                      loading: () => const Center(child: CircularProgressIndicator()),
                      error: (e, _) => Center(child: Text(e.toString())),
                      data: (list) => list.isEmpty
                          ? const Center(child: Text('Sin movimientos registrados.'))
                          : ListView.separated(
                              controller: scrollCtrl,
                              itemCount: list.length,
                              separatorBuilder: (_, __) => const Divider(height: 1),
                              itemBuilder: (_, i) {
                                final m = list[i];
                                return ListTile(
                                  dense: true,
                                  title: Text(m.reason ?? m.movementType),
                                  subtitle: Text(
                                    '${AppFormatters.dateTime(m.createdAt)} • Saldo: ${m.stockAfter}',
                                  ),
                                  trailing: Text(
                                    m.quantityDelta >= 0
                                        ? '+${m.quantityDelta}'
                                        : '${m.quantityDelta}',
                                    style: TextStyle(
                                      fontWeight: FontWeight.bold,
                                      color: m.quantityDelta >= 0
                                          ? AppTheme.emeraldDark
                                          : AppTheme.dangerRed,
                                    ),
                                  ),
                                );
                              },
                            ),
                    ),
                  ),
                ],
              ),
            );
          },
        ),
      ),
    );
  }

  Future<void> _showAdjustStockDialog(ProductModel product) async {
    final deltaCtrl = TextEditingController();
    final reasonCtrl = TextEditingController(text: 'Conteo físico');
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('Ajustar stock: ${product.name}'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: deltaCtrl,
              keyboardType:
                  const TextInputType.numberWithOptions(signed: true),
              decoration: const InputDecoration(
                labelText: 'Variación (+ suma, - resta)',
                hintText: 'Ej. 5 o -2',
              ),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: reasonCtrl,
              decoration: const InputDecoration(labelText: 'Motivo'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Cancelar'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Aplicar'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;
    final delta = int.tryParse(deltaCtrl.text.trim());
    if (delta == null || delta == 0) return;

    try {
      final res = await ref.read(inventoryRepositoryProvider).adjustStock(
            productId: product.id,
            quantityDelta: delta,
            reason: reasonCtrl.text.trim(),
          );
      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      ref.invalidate(pendingOperationsCountProvider);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              res.queuedOffline
                  ? 'Ajuste guardado offline. Se sincronizará al volver la conexión.'
                  : 'Stock actualizado correctamente.',
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final filter = ref.watch(inventoryFilterProvider);
    final productsAsync = ref.watch(productsProvider);
    final categories = ref.watch(categoriesProvider).valueOrNull ?? [];
    final currency = ref.watch(authProvider).session?.business.currency ?? 'S/';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Inventario'),
        actions: [
          IconButton(
            tooltip: 'Escanear código de barras',
            onPressed: () => context.push('/scanner'),
            icon: const Icon(Icons.qr_code_scanner_rounded),
          ),
          IconButton(
            tooltip: 'Registrar compra',
            onPressed: () => context.push('/purchases'),
            icon: const Icon(Icons.add_shopping_cart_rounded),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: AppTheme.emeraldPrimary,
        foregroundColor: Colors.white,
        onPressed: () => context.push('/products/new'),
        icon: const Icon(Icons.add),
        label: const Text('Producto'),
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
            child: Column(
              children: [
                const OfflineSyncBanner(),
                TextField(
                  controller: _searchCtrl,
                  decoration: InputDecoration(
                    hintText: 'Buscar por nombre o código de barras...',
                    prefixIcon: const Icon(Icons.search),
                    suffixIcon: _searchCtrl.text.isNotEmpty
                        ? IconButton(
                            onPressed: () {
                              _searchCtrl.clear();
                              ref.read(inventoryFilterProvider.notifier).state =
                                  InventoryFilter(
                                categoryId: filter.categoryId,
                                lowStockOnly: filter.lowStockOnly,
                              );
                            },
                            icon: const Icon(Icons.close),
                          )
                        : null,
                  ),
                  onChanged: (val) {
                    ref.read(inventoryFilterProvider.notifier).state =
                        InventoryFilter(
                      search: val,
                      categoryId: filter.categoryId,
                      lowStockOnly: filter.lowStockOnly,
                    );
                  },
                ),
                const SizedBox(height: 10),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      FilterChip(
                        label: const Text('Todos'),
                        selected: filter.categoryId == null && !filter.lowStockOnly,
                        onSelected: (_) {
                          ref.read(inventoryFilterProvider.notifier).state =
                              InventoryFilter(search: filter.search);
                        },
                      ),
                      const SizedBox(width: 8),
                      FilterChip(
                        label: const Text('Stock bajo'),
                        selected: filter.lowStockOnly,
                        onSelected: (selected) {
                          ref.read(inventoryFilterProvider.notifier).state =
                              InventoryFilter(
                            search: filter.search,
                            categoryId: filter.categoryId,
                            lowStockOnly: selected,
                          );
                        },
                      ),
                      ...categories.map((cat) {
                        return Padding(
                          padding: const EdgeInsets.only(left: 8),
                          child: FilterChip(
                            label: Text(cat.name),
                            selected: filter.categoryId == cat.id,
                            onSelected: (sel) {
                              ref.read(inventoryFilterProvider.notifier).state =
                                  InventoryFilter(
                                search: filter.search,
                                categoryId: sel ? cat.id : null,
                                lowStockOnly: filter.lowStockOnly,
                              );
                            },
                          ),
                        );
                      }),
                    ],
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: productsAsync.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (err, _) => Center(child: Text(err.toString())),
              data: (res) {
                if (res.products.isEmpty) {
                  return EmptyStateView(
                    icon: Icons.inventory_2_outlined,
                    title: 'Sin productos',
                    message:
                        'Registra tu primer producto manualmente o escanea su código de barras.',
                    actionLabel: 'Registrar producto',
                    onAction: () => context.push('/products/new'),
                  );
                }
                return RefreshIndicator(
                  onRefresh: () async => ref.invalidate(productsProvider),
                  child: ListView.separated(
                    padding: const EdgeInsets.fromLTRB(16, 4, 16, 90),
                    itemCount: res.products.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (_, i) {
                      final p = res.products[i];
                      final badgeColor = p.isOutOfStock
                          ? AppTheme.dangerRed
                          : (p.isLowStock
                              ? AppTheme.warningAmber
                              : AppTheme.emeraldPrimary);
                      final badgeText = p.isOutOfStock
                          ? 'Agotado'
                          : (p.isLowStock ? 'Stock bajo' : 'Disponible');

                      return AppCard(
                        onTap: () => _showMovementsSheet(p),
                        child: Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          p.name,
                                          style: const TextStyle(
                                            fontSize: 15.5,
                                            fontWeight: FontWeight.w700,
                                          ),
                                        ),
                                      ),
                                      Container(
                                        padding: const EdgeInsets.symmetric(
                                            horizontal: 8, vertical: 3),
                                        decoration: BoxDecoration(
                                          color: badgeColor.withValues(alpha: 0.12),
                                          borderRadius: BorderRadius.circular(8),
                                        ),
                                        child: Text(
                                          badgeText,
                                          style: TextStyle(
                                            fontSize: 11,
                                            fontWeight: FontWeight.w700,
                                            color: badgeColor,
                                          ),
                                        ),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    '${p.categoryName ?? 'Sin categoría'}${p.barcode != null ? ' • ${p.barcode}' : ''}',
                                    style: const TextStyle(
                                      fontSize: 12,
                                      color: AppTheme.textSecondary,
                                    ),
                                  ),
                                  const SizedBox(height: 8),
                                  Row(
                                    mainAxisAlignment:
                                        MainAxisAlignment.spaceBetween,
                                    children: [
                                      Text(
                                        'Venta: ${AppFormatters.currency(p.salePrice, symbol: currency)}',
                                        style: const TextStyle(
                                          fontWeight: FontWeight.w700,
                                          color: AppTheme.emeraldDark,
                                        ),
                                      ),
                                      Text(
                                        'Stock: ${p.stockQuantity} ${p.unit}',
                                        style: TextStyle(
                                          fontWeight: FontWeight.w700,
                                          color: badgeColor,
                                        ),
                                      ),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}

