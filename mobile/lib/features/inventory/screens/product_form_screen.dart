import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/inventory_models.dart';
import '../../../providers/app_providers.dart';
import '../../../widgets/app_card.dart';

class ProductFormScreen extends ConsumerStatefulWidget {
  final ProductModel? existingProduct;
  final String? initialBarcode;

  const ProductFormScreen({
    super.key,
    this.existingProduct,
    this.initialBarcode,
  });

  @override
  ConsumerState<ProductFormScreen> createState() => _ProductFormScreenState();
}

class _ProductFormScreenState extends ConsumerState<ProductFormScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameCtrl;
  late final TextEditingController _descCtrl;
  late final TextEditingController _barcodeCtrl;
  late final TextEditingController _purchaseCtrl;
  late final TextEditingController _saleCtrl;
  late final TextEditingController _stockCtrl;
  late final TextEditingController _minStockCtrl;
  late final TextEditingController _unitCtrl;
  int? _categoryId;
  bool _saving = false;

  bool get isEditing => widget.existingProduct != null;

  @override
  void initState() {
    super.initState();
    final p = widget.existingProduct;
    _nameCtrl = TextEditingController(text: p?.name ?? '');
    _descCtrl = TextEditingController(text: p?.description ?? '');
    _barcodeCtrl =
        TextEditingController(text: p?.barcode ?? widget.initialBarcode ?? '');
    _purchaseCtrl =
        TextEditingController(text: p != null ? p.purchasePrice.toString() : '');
    _saleCtrl =
        TextEditingController(text: p != null ? p.salePrice.toString() : '');
    _stockCtrl = TextEditingController(
        text: p != null ? p.stockQuantity.toString() : '0');
    _minStockCtrl =
        TextEditingController(text: p != null ? p.minStock.toString() : '5');
    _unitCtrl = TextEditingController(text: p?.unit ?? 'unidad');
    _categoryId = p?.categoryId;
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _descCtrl.dispose();
    _barcodeCtrl.dispose();
    _purchaseCtrl.dispose();
    _saleCtrl.dispose();
    _stockCtrl.dispose();
    _minStockCtrl.dispose();
    _unitCtrl.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _saving = true);
    try {
      final repo = ref.read(inventoryRepositoryProvider);
      final payload = <String, dynamic>{
        'name': _nameCtrl.text.trim(),
        'description':
            _descCtrl.text.trim().isEmpty ? null : _descCtrl.text.trim(),
        'barcode':
            _barcodeCtrl.text.trim().isEmpty ? null : _barcodeCtrl.text.trim(),
        'category_id': _categoryId,
        'purchase_price': double.parse(_purchaseCtrl.text.trim()),
        'sale_price': double.parse(_saleCtrl.text.trim()),
        'min_stock': int.parse(_minStockCtrl.text.trim()),
        'unit': _unitCtrl.text.trim(),
      };
      if (!isEditing) {
        payload['stock_quantity'] = int.parse(_stockCtrl.text.trim());
        await repo.createProduct(payload);
      } else {
        await repo.updateProduct(widget.existingProduct!.id, payload);
      }

      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(isEditing
                ? 'Producto actualizado.'
                : 'Producto registrado correctamente.'),
          ),
        );
        context.pop(true);
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _deactivate() async {
    if (!isEditing) return;
    setState(() => _saving = true);
    try {
      await ref
          .read(inventoryRepositoryProvider)
          .deactivateProduct(widget.existingProduct!.id);
      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      if (mounted) context.pop(true);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final categories = ref.watch(categoriesProvider).valueOrNull ?? [];

    return Scaffold(
      appBar: AppBar(
        title: Text(isEditing ? 'Editar producto' : 'Registrar producto'),
        actions: [
          if (isEditing)
            IconButton(
              tooltip: 'Desactivar producto',
              onPressed: _saving ? null : _deactivate,
              icon: const Icon(Icons.delete_outline, color: AppTheme.dangerRed),
            ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: AppCard(
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextFormField(
                  controller: _nameCtrl,
                  decoration: const InputDecoration(labelText: 'Nombre del producto *'),
                  validator: (v) => (v == null || v.trim().length < 2)
                      ? 'Ingresa el nombre'
                      : null,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _barcodeCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Código de barras',
                    prefixIcon: Icon(Icons.qr_code_2),
                  ),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<int?>(
                  value: _categoryId,
                  decoration: const InputDecoration(labelText: 'Categoría'),
                  items: [
                    const DropdownMenuItem(value: null, child: Text('Sin categoría')),
                    ...categories.map(
                      (c) => DropdownMenuItem(value: c.id, child: Text(c.name)),
                    ),
                  ],
                  onChanged: (v) => setState(() => _categoryId = v),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _purchaseCtrl,
                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                        decoration: const InputDecoration(labelText: 'Precio compra (S/) *'),
                        validator: (v) =>
                            double.tryParse(v ?? '') == null ? 'Monto inválido' : null,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _saleCtrl,
                        keyboardType: const TextInputType.numberWithOptions(decimal: true),
                        decoration: const InputDecoration(labelText: 'Precio venta (S/) *'),
                        validator: (v) =>
                            double.tryParse(v ?? '') == null ? 'Monto inválido' : null,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    if (!isEditing) ...[
                      Expanded(
                        child: TextFormField(
                          controller: _stockCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'Stock inicial *'),
                          validator: (v) =>
                              int.tryParse(v ?? '') == null ? 'Entero válido' : null,
                        ),
                      ),
                      const SizedBox(width: 12),
                    ],
                    Expanded(
                      child: TextFormField(
                        controller: _minStockCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(labelText: 'Stock mínimo *'),
                        validator: (v) =>
                            int.tryParse(v ?? '') == null ? 'Entero válido' : null,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _unitCtrl,
                        decoration: const InputDecoration(labelText: 'Unidad'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _descCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'Descripción (opcional)'),
                ),
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: _saving ? null : _save,
                  child: Text(_saving
                      ? 'Guardando...'
                      : (isEditing ? 'Guardar cambios' : 'Registrar producto')),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

