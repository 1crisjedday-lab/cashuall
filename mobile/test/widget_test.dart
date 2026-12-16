import 'package:flutter_test/flutter_test.dart';

import 'package:inventario_ia/core/utils/formatters.dart';
import 'package:inventario_ia/models/auth_models.dart';
import 'package:inventario_ia/models/inventory_models.dart';

void main() {
  test('AppFormatters.currency formats Peruvian Soles correctly', () {
    final result = AppFormatters.currency(25.5);
    expect(result.startsWith('S/ '), true);
    expect(result.contains('25'), true);
  });

  test('ProductModel computes low stock and out of stock flags', () {
    final low = ProductModel.fromJson({
      'id': 1,
      'business_id': 1,
      'name': 'Arroz 1kg',
      'purchase_price': 4.0,
      'sale_price': 5.0,
      'stock_quantity': 3,
      'min_stock': 5,
      'unit': 'bolsa',
      'is_active': true,
      'is_synthetic': false,
      'updated_at': '2026-11-25T10:00:00Z',
    });
    expect(low.isLowStock, true);
    expect(low.isOutOfStock, false);

    final out = ProductModel.fromJson({
      'id': 2,
      'business_id': 1,
      'name': 'Inca Kola',
      'purchase_price': 5.0,
      'sale_price': 6.5,
      'stock_quantity': 0,
      'min_stock': 5,
      'unit': 'botella',
      'is_active': true,
      'is_synthetic': false,
      'updated_at': '2026-11-25T10:00:00Z',
    });
    expect(out.isOutOfStock, true);
  });

  test('ForgotPasswordResult parses message and optional preview', () {
    final withPreview = ForgotPasswordResult.fromJson({
      'message': 'Si el correo está registrado, recibirás un código de recuperación.',
      'reset_token_preview': 'ABC123xy',
    });
    expect(withPreview.message.contains('código'), true);
    expect(withPreview.resetTokenPreview, 'ABC123xy');

    final withoutPreview = ForgotPasswordResult.fromJson({
      'message': 'Si el correo está registrado, recibirás un código de recuperación.',
      'reset_token_preview': null,
    });
    expect(withoutPreview.resetTokenPreview, isNull);
  });
}

