import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../models/inventory_models.dart';
import '../../../providers/app_providers.dart';
import '../../../providers/auth_provider.dart';
import '../../../widgets/app_card.dart';

class _PurchaseCartItem {
  final ProductModel product;
  int quantity;
  double unitCost;

  _PurchaseCartItem({
    required this.product,
    this.quantity = 1,
    required this.unitCost,
  });

  double get subtotal => quantity * unitCost;
}

class PurchasesScreen extends ConsumerStatefulWidget {
  const PurchasesScreen({super.key});

  @override
  ConsumerState<PurchasesScreen> createState() => _PurchasesScreenState();
}

class _PurchasesScreenState extends ConsumerState<PurchasesScreen>
    with SingleTickerProviderStateMixin {
  late final TabController _tabCtrl;
  final List<_PurchaseCartItem> _cart = [];
  final _supplierCtrl = TextEditingController();
  final _invoiceCtrl = TextEditingController();
  bool _submitting = false;

  @override
  void initState() {
    super.initState();
    _tabCtrl = TabController(length: 2, vsync: this);
  }

  @override
  void dispose() {
    _tabCtrl.dispose();
    _supplierCtrl.dispose();
    _invoiceCtrl.dispose();
    super.dispose();
  }

  double get _total => _cart.fold(0.0, (s, item) => s + item.subtotal);

  void _addProduct(ProductModel p) {
    final idx = _cart.indexWhere((c) => c.product.id == p.id);
    setState(() {
      if (idx >= 0) {
        _cart[idx].quantity++;
      } else {
        _cart.add(_PurchaseCartItem(product: p, unitCost: p.purchasePrice));
      }
    });
  }

  Future<void> _submitPurchase() async {
    if (_cart.isEmpty) return;
    setState(() => _submitting = true);
    try {
      final res = await ref.read(transactionRepositoryProvider).registerPurchase(
            items: _cart
                .map((c) => {
                      'product_id': c.product.id,
                      'quantity': c.quantity,
                      'unit_cost': c.unitCost,
                    })
                .toList(),
            supplierName: _supplierCtrl.text.trim(),
            invoiceNumber: _invoiceCtrl.text.trim(),
          );
      setState(() {
        _cart.clear();
        _supplierCtrl.clear();
        _invoiceCtrl.clear();
      });
      ref.invalidate(purchasesListProvider);
      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      ref.invalidate(notificationsProvider);
      ref.invalidate(pendingOperationsCountProvider);

      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              res.queuedOffline
                  ? 'Compra guardada offline para sincronizar.'
                  : 'Compra registrada y stock aumentado.',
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
    final purchasesAsync = ref.watch(purchasesListProvider);
    final currency = ref.watch(authProvider).session?.business.currency ?? 'S/';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Registro de compras'),
        actions: [
          IconButton(
            tooltip: 'Escanear factura con IA',
            onPressed: () => context.push('/invoice-scanner'),
            icon: const Icon(Icons.document_scanner_outlined),
          ),
        ],
        bottom: TabBar(
          controller: _tabCtrl,
          tabs: const [
            Tab(text: 'Nueva compra'),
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
              AppCard(
                color: AppTheme.emeraldLight.withValues(alpha: 0.35),
                onTap: () => context.push('/invoice-scanner'),
                child: const Row(
                  children: [
                    Icon(Icons.document_scanner_rounded, color: AppTheme.emeraldDark),
                    SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        '¿Tienes una factura física? Escanéala con OCR + Gemini IA',
                        style: TextStyle(fontWeight: FontWeight.w600),
                      ),
                    ),
                    Icon(Icons.chevron_right),
                  ],
                ),
              ),
              const SizedBox(height: 12),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    TextField(
                      controller: _supplierCtrl,
                      decoration: const InputDecoration(labelText: 'Proveedor (opcional)'),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _invoiceCtrl,
                      decoration: const InputDecoration(labelText: 'N° de comprobante'),
                    ),
                    const SizedBox(height: 14),
                    const Text(
                      'Agregar productos a reponer',
                      style: TextStyle(fontWeight: FontWeight.w700),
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
                            label: Text(p.name),
                            onPressed: () => _addProduct(p),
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
                    const Text('Detalle de compra',
                        style: TextStyle(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 8),
                    if (_cart.isEmpty)
                      const Text('Sin ítems seleccionados.',
                          style: TextStyle(color: AppTheme.textSecondary))
                    else
                      ..._cart.map((item) => ListTile(
                            contentPadding: EdgeInsets.zero,
                            title: Text(item.product.name),
                            subtitle: Text(
                              'Costo u.: ${AppFormatters.currency(item.unitCost, symbol: currency)} • Subtotal: ${AppFormatters.currency(item.subtotal, symbol: currency)}',
                            ),
                            trailing: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                IconButton(
                                  icon: const Icon(Icons.remove_circle_outline),
                                  onPressed: () => setState(() {
                                    if (item.quantity > 1) {
                                      item.quantity--;
                                    } else {
                                      _cart.remove(item);
                                    }
                                  }),
                                ),
                                Text('${item.quantity}'),
                                IconButton(
                                  icon: const Icon(Icons.add_circle_outline),
                                  onPressed: () => setState(() => item.quantity++),
                                ),
                              ],
                            ),
                          )),
                    const Divider(),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text('Total compra',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        Text(
                          AppFormatters.currency(_total, symbol: currency),
                          style: const TextStyle(
                              fontSize: 19,
                              fontWeight: FontWeight.w800,
                              color: AppTheme.emeraldDark),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    FilledButton(
                      onPressed:
                          (_cart.isEmpty || _submitting) ? null : _submitPurchase,
                      child: Text(
                          _submitting ? 'Guardando...' : 'Registrar compra e ingresar stock'),
                    ),
                  ],
                ),
              ),
            ],
          ),
          purchasesAsync.when(
            loading: () => const Center(child: CircularProgressIndicator()),
            error: (e, _) => Center(child: Text(e.toString())),
            data: (list) => list.isEmpty
                ? const Center(child: Text('No hay compras registradas.'))
                : ListView.separated(
                    padding: const EdgeInsets.all(16),
                    itemCount: list.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (_, i) {
                      final p = list[i];
                      return AppCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Expanded(
                                  child: Text(
                                    p.supplierName ?? 'Compra #${p.id}',
                                    style: const TextStyle(fontWeight: FontWeight.w700),
                                  ),
                                ),
                                Text(
                                  AppFormatters.currency(p.totalAmount,
                                      symbol: currency),
                                  style: const TextStyle(
                                      fontWeight: FontWeight.w800,
                                      color: AppTheme.emeraldDark),
                                ),
                              ],
                            ),
                            Text(
                              '${AppFormatters.dateTime(p.purchaseDate)}${p.invoiceNumber != null ? ' • ${p.invoiceNumber}' : ''}',
                              style: const TextStyle(
                                  fontSize: 12, color: AppTheme.textSecondary),
                            ),
                            const SizedBox(height: 6),
                            ...p.details.map(
                              (d) => Text(
                                '• ${d.productName ?? 'Producto #${d.productId}'}: +${d.quantity} u.',
                                style: const TextStyle(fontSize: 13),
                              ),
                            ),
                          ],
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

