import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../models/inventory_models.dart';
import '../../../providers/app_providers.dart';
import '../../../providers/auth_provider.dart';
import '../../../widgets/app_card.dart';
import '../../../widgets/offline_sync_banner.dart';

class _SaleCartItem {
  final ProductModel product;
  int quantity;
  double unitPrice;

  _SaleCartItem({
    required this.product,
    this.quantity = 1,
    required this.unitPrice,
  });

  double get subtotal => quantity * unitPrice;
}

class SalesScreen extends ConsumerStatefulWidget {
  const SalesScreen({super.key});

  @override
  ConsumerState<SalesScreen> createState() => _SalesScreenState();
}

class _SalesScreenState extends ConsumerState<SalesScreen>
    with SingleTickerProviderStateMixin {
  late final TabController _tabCtrl;
  final List<_SaleCartItem> _cart = [];
  String _paymentMethod = 'efectivo';
  final _notesCtrl = TextEditingController();
  bool _submitting = false;

  @override
  void initState() {
    super.initState();
    _tabCtrl = TabController(length: 2, vsync: this);
  }

  @override
  void dispose() {
    _tabCtrl.dispose();
    _notesCtrl.dispose();
    super.dispose();
  }

  double get _total => _cart.fold(0.0, (sum, item) => sum + item.subtotal);

  void _addProductToCart(ProductModel p) {
    final idx = _cart.indexWhere((c) => c.product.id == p.id);
    setState(() {
      if (idx >= 0) {
        _cart[idx].quantity += 1;
      } else {
        _cart.add(_SaleCartItem(product: p, unitPrice: p.salePrice));
      }
    });
  }

  Future<void> _submitSale() async {
    if (_cart.isEmpty) return;
    setState(() => _submitting = true);
    try {
      final res = await ref.read(transactionRepositoryProvider).registerSale(
            items: _cart
                .map((c) => {
                      'product_id': c.product.id,
                      'quantity': c.quantity,
                      'unit_price': c.unitPrice,
                    })
                .toList(),
            paymentMethod: _paymentMethod,
            notes: _notesCtrl.text.trim(),
          );
      setState(() {
        _cart.clear();
        _notesCtrl.clear();
      });
      ref.invalidate(salesListProvider);
      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      ref.invalidate(notificationsProvider);
      ref.invalidate(pendingOperationsCountProvider);

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              res.queuedOffline
                  ? 'Venta guardada offline. Se sincronizará cuando vuelva internet.'
                  : 'Venta registrada y stock actualizado.',
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final productsAsync = ref.watch(productsProvider);
    final salesAsync = ref.watch(salesListProvider);
    final currency = ref.watch(authProvider).session?.business.currency ?? 'S/';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Ventas y Compras'),
        actions: [
          TextButton.icon(
            onPressed: () => context.push('/purchases'),
            icon: const Icon(Icons.add_shopping_cart_rounded, size: 18),
            label: const Text('Compras'),
          ),
        ],
        bottom: TabBar(
          controller: _tabCtrl,
          tabs: const [
            Tab(text: 'Nueva venta'),
            Tab(text: 'Historial'),
          ],
        ),
      ),
      body: TabBarView(
        controller: _tabCtrl,
        children: [
          ListView(
            padding: const EdgeInsets.all(16),
            children: [
              const OfflineSyncBanner(),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Seleccionar productos',
                      style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 8),
                    productsAsync.when(
                      loading: () => const LinearProgressIndicator(),
                      error: (e, _) => Text(e.toString()),
                      data: (res) => Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: res.products.take(15).map((p) {
                          return ActionChip(
                            avatar: const Icon(Icons.add, size: 16),
                            label: Text('${p.name} (${p.stockQuantity})'),
                            onPressed: () => _addProductToCart(p),
                          );
                        }).toList(),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Detalle de venta',
                      style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 10),
                    if (_cart.isEmpty)
                      const Padding(
                        padding: EdgeInsets.symmetric(vertical: 14),
                        child: Text(
                          'Agrega productos desde la lista superior.',
                          style: TextStyle(color: AppTheme.textSecondary),
                        ),
                      )
                    else
                      ..._cart.map((item) {
                        return ListTile(
                          contentPadding: EdgeInsets.zero,
                          title: Text(item.product.name,
                              style: const TextStyle(fontWeight: FontWeight.w600)),
                          subtitle: Text(
                            '${AppFormatters.currency(item.unitPrice, symbol: currency)} x ${item.quantity} = ${AppFormatters.currency(item.subtotal, symbol: currency)}',
                          ),
                          trailing: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              IconButton(
                                icon: const Icon(Icons.remove_circle_outline),
                                onPressed: () {
                                  setState(() {
                                    if (item.quantity > 1) {
                                      item.quantity--;
                                    } else {
                                      _cart.remove(item);
                                    }
                                  });
                                },
                              ),
                              Text('${item.quantity}',
                                  style: const TextStyle(fontWeight: FontWeight.bold)),
                              IconButton(
                                icon: const Icon(Icons.add_circle_outline),
                                onPressed: () => setState(() => item.quantity++),
                              ),
                            ],
                          ),
                        );
                      }),
                    const Divider(),
                    DropdownButtonFormField<String>(
                      value: _paymentMethod,
                      decoration: const InputDecoration(labelText: 'Método de pago'),
                      items: const [
                        DropdownMenuItem(value: 'efectivo', child: Text('Efectivo')),
                        DropdownMenuItem(value: 'yape', child: Text('Yape / Plin')),
                        DropdownMenuItem(value: 'tarjeta', child: Text('Tarjeta')),
                        DropdownMenuItem(value: 'transferencia', child: Text('Transferencia')),
                      ],
                      onChanged: (v) => setState(() => _paymentMethod = v ?? 'efectivo'),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _notesCtrl,
                      decoration: const InputDecoration(labelText: 'Notas (opcional)'),
                    ),
                    const SizedBox(height: 14),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Total a cobrar',
                            style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                        Text(
                          AppFormatters.currency(_total, symbol: currency),
                          style: const TextStyle(
                            fontSize: 21,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.emeraldDark,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),
                    FilledButton(
                      onPressed: (_cart.isEmpty || _submitting) ? null : _submitSale,
                      child: Text(_submitting ? 'Registrando...' : 'Confirmar venta'),
                    ),
                  ],
                ),
              ),
            ],
          ),
          salesAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => Center(child: Text(e.toString())),
            data: (sales) => sales.isEmpty
                ? const Center(child: Text('Aún no hay ventas registradas.'))
                : RefreshIndicator(
                    onRefresh: () async => ref.invalidate(salesListProvider),
                    child: ListView.separated(
                      padding: const EdgeInsets.all(16),
                      itemCount: sales.length,
                      separatorBuilder: (_, __) => const SizedBox(height: 10),
                      itemBuilder: (_, i) {
                        final s = sales[i];
                        return AppCard(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(
                                    'Venta #${s.id} • ${s.paymentMethod.toUpperCase()}',
                                    style: const TextStyle(fontWeight: FontWeight.w700),
                                  ),
                                  Text(
                                    AppFormatters.currency(s.totalAmount,
                                        symbol: currency),
                                    style: const TextStyle(
                                      fontWeight: FontWeight.w800,
                                      color: AppTheme.emeraldDark,
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 4),
                              Text(
                                AppFormatters.dateTime(s.saleDate),
                                style: const TextStyle(
                                  fontSize: 12,
                                  color: AppTheme.textSecondary,
                                ),
                              ),
                              const SizedBox(height: 6),
                              ...s.details.map(
                                (d) => Text(
                                  '• ${d.productName ?? 'Producto #${d.productId}'}: ${d.quantity} x ${AppFormatters.currency(d.unitPrice, symbol: currency)}',
                                  style: const TextStyle(fontSize: 13),
                                ),
                              ),
                            ],
                          ),
                        );
                      },
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

