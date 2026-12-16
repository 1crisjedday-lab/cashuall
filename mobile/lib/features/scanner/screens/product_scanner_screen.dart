import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../models/inventory_models.dart';
import '../../../providers/app_providers.dart';
import '../../../providers/auth_provider.dart';
import '../../../widgets/app_card.dart';

class ProductScannerScreen extends ConsumerStatefulWidget {
  const ProductScannerScreen({super.key});

  @override
  ConsumerState<ProductScannerScreen> createState() =>
      _ProductScannerScreenState();
}

class _ProductScannerScreenState extends ConsumerState<ProductScannerScreen> {
  final MobileScannerController _scannerCtrl = MobileScannerController();
  final TextEditingController _manualCtrl = TextEditingController();
  bool _searching = false;
  String? _lastCode;
  ProductModel? _foundProduct;
  bool _notFound = false;

  @override
  void dispose() {
    _scannerCtrl.dispose();
    _manualCtrl.dispose();
    super.dispose();
  }

  Future<void> _lookup(String code) async {
    final trimmed = code.trim();
    if (trimmed.isEmpty || _searching) return;
    setState(() {
      _searching = true;
      _lastCode = trimmed;
      _foundProduct = null;
      _notFound = false;
    });
    try {
      final prod =
          await ref.read(inventoryRepositoryProvider).lookupBarcode(trimmed);
      if (mounted) {
        setState(() {
          _foundProduct = prod;
          _notFound = prod == null;
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _searching = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final currency = ref.watch(authProvider).session?.business.currency ?? 'S/';

    return Scaffold(
      appBar: AppBar(title: const Text('Escáner de productos')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: SizedBox(
              height: 240,
              child: Stack(
                children: [
                  MobileScanner(
                    controller: _scannerCtrl,
                    errorBuilder: (context, error, child) => Container(
                      color: AppTheme.textPrimary,
                      alignment: Alignment.center,
                      padding: const EdgeInsets.all(18),
                      child: const Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            Icons.no_photography_outlined,
                            color: Colors.white,
                            size: 32,
                          ),
                          SizedBox(height: 8),
                          Text(
                            'No se pudo iniciar la cámara. Revisa los permisos y tu conexión a internet (el escáner web usa ZXing). También puedes ingresar el código manualmente.',
                            textAlign: TextAlign.center,
                            style:
                                TextStyle(color: Colors.white, fontSize: 12.5),
                          ),
                        ],
                      ),
                    ),
                    onDetect: (capture) {
                      final raw = capture.barcodes.firstOrNull?.rawValue;
                      if (raw != null && raw != _lastCode) {
                        _lookup(raw);
                      }
                    },
                  ),
                  Center(
                    child: Container(
                      width: 220,
                      height: 110,
                      decoration: BoxDecoration(
                        border: Border.all(
                            color: AppTheme.emeraldPrimary, width: 2.5),
                        borderRadius: BorderRadius.circular(14),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 8),
          const Text(
            'El escáner de cámara requiere permiso de cámara e internet. Si no está disponible, ingresa el código manualmente.',
            style: TextStyle(fontSize: 12, color: AppTheme.textSecondary),
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _manualCtrl,
                  decoration: const InputDecoration(
                    labelText: 'O ingresa el código manualmente',
                    prefixIcon: Icon(Icons.qr_code_2),
                  ),
                  onSubmitted: _lookup,
                ),
              ),
              const SizedBox(width: 10),
              SizedBox(
                width: 96,
                child: FilledButton(
                  onPressed:
                      _searching ? null : () => _lookup(_manualCtrl.text),
                  child: const Text('Buscar'),
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          if (_searching) const Center(child: CircularProgressIndicator()),
          if (_foundProduct != null)
            AppCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.check_circle,
                          color: AppTheme.emeraldPrimary),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          _foundProduct!.name,
                          style: const TextStyle(
                              fontSize: 17, fontWeight: FontWeight.w700),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text('Código: ${_foundProduct!.barcode ?? _lastCode}'),
                  Text(
                      'Precio venta: ${AppFormatters.currency(_foundProduct!.salePrice, symbol: currency)}'),
                  Text(
                      'Stock disponible: ${_foundProduct!.stockQuantity} ${_foundProduct!.unit}'),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: () => context.push(
                            '/products/edit/${_foundProduct!.id}',
                            extra: _foundProduct,
                          ),
                          child: const Text('Editar'),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: FilledButton(
                          onPressed: () {
                            setState(() {
                              _lastCode = null;
                              _foundProduct = null;
                            });
                          },
                          child: const Text('Escanear otro'),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          if (_notFound && _lastCode != null)
            AppCard(
              color: AppTheme.warningAmber.withValues(alpha: 0.08),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Producto no registrado',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'No existe ningún producto con el código "$_lastCode" en tu negocio. Puedes registrarlo ahora completando sus datos.',
                  ),
                  const SizedBox(height: 14),
                  FilledButton.icon(
                    onPressed: () => context.push(
                      '/products/new?barcode=${Uri.encodeComponent(_lastCode!)}',
                    ),
                    icon: const Icon(Icons.add),
                    label: const Text('Registrar producto con este código'),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
