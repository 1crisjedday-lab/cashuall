import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:inventario_ia/core/errors/api_exception.dart';
import 'package:inventario_ia/models/auth_models.dart';
import 'package:inventario_ia/models/transaction_models.dart';

void main() {
  test('AuthSession.fromJson parses nested user and business', () {
    final session = AuthSession.fromJson({
      'role': 'admin',
      'user': {
        'id': 7,
        'email': 'admin@bodega.pe',
        'full_name': 'Ana Pérez',
        'is_active': true,
      },
      'business': {
        'id': 3,
        'name': 'Bodega San Martín',
        'ruc': '20123456789',
        'address': 'Av. Perú 123',
        'phone': '999888777',
        'currency': 'S/',
        'allow_negative_stock': false,
      },
    });

    expect(session.role, 'admin');
    expect(session.isAdmin, true);
    expect(session.user.id, 7);
    expect(session.user.fullName, 'Ana Pérez');
    expect(session.business.name, 'Bodega San Martín');
    expect(session.business.currency, 'S/');
  });

  test('SaleModel.fromJson parses amounts, details and defaults', () {
    final sale = SaleModel.fromJson({
      'id': 12,
      'total_amount': '10.40',
      'sale_date': '2026-12-04T10:30:00Z',
      'details': [
        {
          'product_id': 1,
          'product_name': 'Arroz Costeño 1kg',
          'quantity': 2,
          'unit_price': 5.2,
          'subtotal': 10.4,
        },
      ],
    });

    expect(sale.totalAmount, 10.4);
    expect(sale.paymentMethod, 'efectivo');
    expect(sale.isSynthetic, false);
    expect(sale.details, hasLength(1));
    expect(sale.details.first.quantity, 2);
    expect(sale.details.first.subtotal, 10.4);

    final emptySale = SaleModel.fromJson({
      'id': 13,
      'total_amount': 0,
      'payment_method': 'yape',
      'sale_date': '2026-12-04T11:00:00Z',
    });
    expect(emptySale.paymentMethod, 'yape');
    expect(emptySale.details, isEmpty);
  });

  test('PurchaseModel.fromJson parses supplier, invoice and details', () {
    final purchase = PurchaseModel.fromJson({
      'id': 5,
      'supplier_name': 'Distribuidora Andina',
      'invoice_number': 'F001-123',
      'total_amount': 42.0,
      'source': 'invoice_ai',
      'purchase_date': '2026-12-04T09:00:00Z',
      'is_synthetic': true,
      'details': [
        {
          'product_id': 2,
          'product_name': 'Inca Kola 1.5L',
          'quantity': 6,
          'unit_cost': 7.0,
          'subtotal': 42.0,
        },
      ],
    });

    expect(purchase.supplierName, 'Distribuidora Andina');
    expect(purchase.invoiceNumber, 'F001-123');
    expect(purchase.source, 'invoice_ai');
    expect(purchase.isSynthetic, true);
    expect(purchase.details.single.unitCost, 7.0);
  });

  test('ApiException maps connection errors to network_error', () {
    final error = DioException(
      requestOptions: RequestOptions(path: '/auth/login'),
      type: DioExceptionType.connectionError,
    );

    final parsed = ApiException.fromDioError(error);

    expect(parsed.code, 'network_error');
    expect(parsed.statusCode, isNull);
    expect(parsed.message, contains('No se pudo conectar'));
  });

  test('ApiException extracts detail, code and status from API response', () {
    final options = RequestOptions(path: '/auth/forgot-password');
    final error = DioException(
      requestOptions: options,
      type: DioExceptionType.badResponse,
      response: Response(
        requestOptions: options,
        statusCode: 409,
        data: {
          'detail': 'Ya existe una cuenta registrada con este correo.',
          'code': 'conflict',
        },
      ),
    );

    final parsed = ApiException.fromDioError(error);

    expect(parsed.statusCode, 409);
    expect(parsed.code, 'conflict');
    expect(parsed.message, 'Ya existe una cuenta registrada con este correo.');
    expect(parsed.toString(), parsed.message);
  });

  test('ApiException handles non-map error payloads', () {
    final options = RequestOptions(path: '/products');
    final error = DioException(
      requestOptions: options,
      type: DioExceptionType.badResponse,
      response: Response(
        requestOptions: options,
        statusCode: 500,
        data: 'Internal Server Error',
      ),
    );

    final parsed = ApiException.fromDioError(error);

    expect(parsed.statusCode, 500);
    expect(parsed.code, isNull);
    expect(parsed.message, 'Error inesperado (500).');
  });
}
