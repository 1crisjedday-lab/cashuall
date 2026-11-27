class SaleDetailModel {
  final int productId;
  final String? productName;
  final int quantity;
  final double unitPrice;
  final double subtotal;

  const SaleDetailModel({
    required this.productId,
    this.productName,
    required this.quantity,
    required this.unitPrice,
    required this.subtotal,
  });

  factory SaleDetailModel.fromJson(Map<String, dynamic> json) {
    return SaleDetailModel(
      productId: json['product_id'] as int,
      productName: json['product_name'] as String?,
      quantity: json['quantity'] as int,
      unitPrice: double.tryParse(json['unit_price'].toString()) ?? 0.0,
      subtotal: double.tryParse(json['subtotal'].toString()) ?? 0.0,
    );
  }
}

class SaleModel {
  final int id;
  final double totalAmount;
  final String paymentMethod;
  final String? notes;
  final DateTime saleDate;
  final bool isSynthetic;
  final List<SaleDetailModel> details;

  const SaleModel({
    required this.id,
    required this.totalAmount,
    required this.paymentMethod,
    this.notes,
    required this.saleDate,
    required this.isSynthetic,
    required this.details,
  });

  factory SaleModel.fromJson(Map<String, dynamic> json) {
    return SaleModel(
      id: json['id'] as int,
      totalAmount: double.tryParse(json['total_amount'].toString()) ?? 0.0,
      paymentMethod: json['payment_method'] as String? ?? 'efectivo',
      notes: json['notes'] as String?,
      saleDate: DateTime.parse(json['sale_date'] as String),
      isSynthetic: json['is_synthetic'] as bool? ?? false,
      details: (json['details'] as List<dynamic>? ?? [])
          .map((e) => SaleDetailModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class PurchaseDetailModel {
  final int productId;
  final String? productName;
  final int quantity;
  final double unitCost;
  final double subtotal;

  const PurchaseDetailModel({
    required this.productId,
    this.productName,
    required this.quantity,
    required this.unitCost,
    required this.subtotal,
  });

  factory PurchaseDetailModel.fromJson(Map<String, dynamic> json) {
    return PurchaseDetailModel(
      productId: json['product_id'] as int,
      productName: json['product_name'] as String?,
      quantity: json['quantity'] as int,
      unitCost: double.tryParse(json['unit_cost'].toString()) ?? 0.0,
      subtotal: double.tryParse(json['subtotal'].toString()) ?? 0.0,
    );
  }
}

class PurchaseModel {
  final int id;
  final String? supplierName;
  final String? invoiceNumber;
  final double totalAmount;
  final String source;
  final DateTime purchaseDate;
  final bool isSynthetic;
  final List<PurchaseDetailModel> details;

  const PurchaseModel({
    required this.id,
    this.supplierName,
    this.invoiceNumber,
    required this.totalAmount,
    required this.source,
    required this.purchaseDate,
    required this.isSynthetic,
    required this.details,
  });

  factory PurchaseModel.fromJson(Map<String, dynamic> json) {
    return PurchaseModel(
      id: json['id'] as int,
      supplierName: json['supplier_name'] as String?,
      invoiceNumber: json['invoice_number'] as String?,
      totalAmount: double.tryParse(json['total_amount'].toString()) ?? 0.0,
      source: json['source'] as String? ?? 'manual',
      purchaseDate: DateTime.parse(json['purchase_date'] as String),
      isSynthetic: json['is_synthetic'] as bool? ?? false,
      details: (json['details'] as List<dynamic>? ?? [])
          .map((e) => PurchaseDetailModel.fromJson(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

