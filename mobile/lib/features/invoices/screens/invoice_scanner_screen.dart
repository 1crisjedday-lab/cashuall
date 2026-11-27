import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/intelligence_models.dart';
import '../../../models/inventory_models.dart';
import '../../../providers/app_providers.dart';
import '../../../services/ocr_service.dart';
import '../../../widgets/app_card.dart';

class InvoiceScannerScreen extends ConsumerStatefulWidget {
  const InvoiceScannerScreen({super.key});

  @override
  ConsumerState<InvoiceScannerScreen> createState() =>
      _InvoiceScannerScreenState();
}

class _InvoiceScannerScreenState extends ConsumerState<InvoiceScannerScreen> {
  final ImagePicker _picker = ImagePicker();
  final OcrService _ocr = OcrService();
  final TextEditingController _ocrCtrl = TextEditingController();
  final TextEditingController _supplierCtrl = TextEditingController();
  final TextEditingController _invoiceCtrl = TextEditingController();

  bool _processing = false;
  bool _savingPurchase = false;
  InvoiceInterpretModel? _parsed;
  List<ParsedInvoiceItemModel> _editableItems = [];

  @override
  void dispose() {
    _ocrCtrl.dispose();
    _supplierCtrl.dispose();
    _invoiceCtrl.dispose();
    super.dispose();
  }

  Future<void> _captureAndRecognize(ImageSource source) async {
    final picked = await _picker.pickImage(source: source, imageQuality: 85);
    if (picked == null) return;
    setState(() => _processing = true);
    try {
      final text = await _ocr.extractTextFromImage(File(picked.path));
      _ocrCtrl.text = text;
      if (text.length < 5) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text(
                  'No se detectó texto legible. Intenta con mejor iluminación o ingresa los datos manualmente.'),
            ),
          );
        }
        return;
      }
      await _interpretOcrText();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('Error OCR: $e')));
      }
    } finally {
      if (mounted) setState(() => _processing = false);
    }
  }

  Future<void> _interpretOcrText() async {
    final text = _ocrCtrl.text.trim();
    if (text.length < 5) return;
    setState(() => _processing = true);
    try {
      final res = await ref
          .read(intelligenceRepositoryProvider)
          .interpretInvoiceText(text);
      setState(() {
        _parsed = res;
        _supplierCtrl.text = res.supplierName ?? '';
        _invoiceCtrl.text = res.invoiceNumber ?? '';
        _editableItems = List.from(res.items);
      });
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _processing = false);
    }
  }

  Future<void> _confirmAndSavePurchase() async {
    final validItems = _editableItems
        .where((i) => i.matchedProductId != null && i.quantity > 0)
        .toList();
    if (validItems.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
              'Asocia al menos un ítem con un producto de tu inventario antes de confirmar.'),
        ),
      );
      return;
    }

    setState(() => _savingPurchase = true);
    try {
      await ref.read(transactionRepositoryProvider).registerPurchase(
            items: validItems
                .map((i) => {
                      'product_id': i.matchedProductId,
                      'quantity': i.quantity,
                      'unit_cost': i.unitCost,
                    })
                .toList(),
            supplierName: _supplierCtrl.text.trim(),
            invoiceNumber: _invoiceCtrl.text.trim(),
            source: 'invoice_ocr',
          );
      ref.invalidate(purchasesListProvider);
      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      ref.invalidate(notificationsProvider);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Compra confirmada y stock actualizado correctamente.'),
          ),
        );
        context.pop();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _savingPurchase = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final products = ref.watch(productsProvider).valueOrNull?.products ?? <ProductModel>[];

    return Scaffold(
      appBar: AppBar(title: const Text('Escáner inteligente de facturas')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          AppCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text(
                  '1. Captura o pega el texto de la factura',
                  style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        onPressed: _processing
                            ? null
                            : () => _captureAndRecognize(ImageSource.camera),
                        icon: const Icon(Icons.camera_alt_outlined),
                        label: const Text('Cámara'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: OutlinedButton.icon(
                        onPressed: _processing
                            ? null
                            : () => _captureAndRecognize(ImageSource.gallery),
                        icon: const Icon(Icons.photo_library_outlined),
                        label: const Text('Galería'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _ocrCtrl,
                  maxLines: 4,
                  decoration: const InputDecoration(
                    labelText: 'Texto OCR extraído (puedes editarlo)',
                  ),
                ),
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: _processing ? null : _interpretOcrText,
                  icon: const Icon(Icons.auto_awesome),
                  label: Text(_processing
                      ? 'Interpretando con IA...'
                      : 'Interpretar texto con IA'),
                ),
              ],
            ),
          ),
          if (_parsed != null) ...[
            const SizedBox(height: 14),
            if (_parsed!.warnings.isNotEmpty)
              AppCard(
                color: AppTheme.warningAmber.withValues(alpha: 0.1),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: _parsed!.warnings
                      .map((w) => Padding(
                            padding: const EdgeInsets.only(bottom: 4),
                            child: Text('⚠ $w',
                                style: const TextStyle(fontSize: 12.5)),
                          ))
                      .toList(),
                ),
              ),
            const SizedBox(height: 12),
            AppCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text(
                    '2. Revisa y corrige antes de guardar',
                    style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _supplierCtrl,
                    decoration: const InputDecoration(labelText: 'Proveedor'),
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _invoiceCtrl,
                    decoration: const InputDecoration(labelText: 'N° de comprobante'),
                  ),
                  const SizedBox(height: 14),
                  ..._editableItems.asMap().entries.map((entry) {
                    final idx = entry.key;
                    final item = entry.value;
                    return Container(
                      margin: const EdgeInsets.only(bottom: 10),
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppTheme.subtleGray,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  item.rawName,
                                  style: const TextStyle(fontWeight: FontWeight.w700),
                                ),
                              ),
                              IconButton(
                                icon: const Icon(Icons.close, size: 18),
                                onPressed: () =>
                                    setState(() => _editableItems.removeAt(idx)),
                              ),
                            ],
                          ),
                          DropdownButtonFormField<int?>(
                            value: products.any((p) => p.id == item.matchedProductId)
                                ? item.matchedProductId
                                : null,
                            decoration: const InputDecoration(
                                labelText: 'Producto en tu inventario'),
                            items: [
                              const DropdownMenuItem(
                                  value: null, child: Text('Seleccionar producto...')),
                              ...products.map((p) => DropdownMenuItem(
                                    value: p.id,
                                    child: Text(p.name),
                                  )),
                            ],
                            onChanged: (v) =>
                                setState(() => item.matchedProductId = v),
                          ),
                          const SizedBox(height: 8),
                          Row(
                            children: [
                              Expanded(
                                child: TextFormField(
                                  initialValue: item.quantity.toString(),
                                  keyboardType: TextInputType.number,
                                  decoration:
                                      const InputDecoration(labelText: 'Cantidad'),
                                  onChanged: (v) => item.quantity =
                                      int.tryParse(v) ?? item.quantity,
                                ),
                              ),
                              const SizedBox(width: 10),
                              Expanded(
                                child: TextFormField(
                                  initialValue: item.unitCost.toString(),
                                  keyboardType:
                                      const TextInputType.numberWithOptions(
                                          decimal: true),
                                  decoration: const InputDecoration(
                                      labelText: 'Costo unit. (S/)'),
                                  onChanged: (v) => item.unitCost =
                                      double.tryParse(v) ?? item.unitCost,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    );
                  }),
                  const SizedBox(height: 12),
                  FilledButton(
                    onPressed: _savingPurchase ? null : _confirmAndSavePurchase,
                    child: Text(_savingPurchase
                        ? 'Registrando compra...'
                        : 'Confirmar y registrar compra'),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

