class CategoryModel {
  final int id;
  final int businessId;
  final String name;
  final String? description;
  final String colorHex;

  const CategoryModel({
    required this.id,
    required this.businessId,
    required this.name,
    this.description,
    required this.colorHex,
  });

  factory CategoryModel.fromJson(Map<String, dynamic> json) {
    return CategoryModel(
      id: json['id'] as int,
      businessId: json['business_id'] as int,
      name: json['name'] as String,
      description: json['description'] as String?,
      colorHex: json['color_hex'] as String? ?? '#059669',
    );
  }
}

class ProductModel {
  final int id;
  final int businessId;
  final int? categoryId;
  final String? categoryName;
  final String name;
  final String? description;
  final String? barcode;
  final double purchasePrice;
  final double salePrice;
  final int stockQuantity;
  final int minStock;
  final String unit;
  final bool isActive;
  final bool isSynthetic;
  final bool isLowStock;
  final bool isOutOfStock;
  final DateTime updatedAt;

  const ProductModel({
    required this.id,
    required this.businessId,
    this.categoryId,
    this.categoryName,
    required this.name,
    this.description,
    this.barcode,
    required this.purchasePrice,
    required this.salePrice,
    required this.stockQuantity,
    required this.minStock,
    required this.unit,
    required this.isActive,
    required this.isSynthetic,
    required this.isLowStock,
    required this.isOutOfStock,
    required this.updatedAt,
  });

  factory ProductModel.fromJson(Map<String, dynamic> json) {
    final stock = json['stock_quantity'] as int? ?? 0;
    final minStock = json['min_stock'] as int? ?? 5;
    return ProductModel(
      id: json['id'] as int,
      businessId: json['business_id'] as int? ?? 0,
      categoryId: json['category_id'] as int?,
      categoryName: json['category_name'] as String?,
      name: json['name'] as String,
      description: json['description'] as String?,
      barcode: json['barcode'] as String?,
      purchasePrice: double.tryParse(json['purchase_price'].toString()) ?? 0.0,
      salePrice: double.tryParse(json['sale_price'].toString()) ?? 0.0,
      stockQuantity: stock,
      minStock: minStock,
      unit: json['unit'] as String? ?? 'unidad',
      isActive: json['is_active'] == true || json['is_active'] == 1,
      isSynthetic: json['is_synthetic'] == true || json['is_synthetic'] == 1,
      isLowStock: json['is_low_stock'] as bool? ?? (stock > 0 && stock <= minStock),
      isOutOfStock: json['is_out_of_stock'] as bool? ?? (stock <= 0),
      updatedAt: DateTime.tryParse(json['updated_at']?.toString() ?? '') ??
          DateTime.now().toUtc(),
    );
  }

  Map<String, dynamic> toCacheMap() => {
        'id': id,
        'business_id': businessId,
        'category_id': categoryId,
        'category_name': categoryName,
        'name': name,
        'description': description,
        'barcode': barcode,
        'purchase_price': purchasePrice,
        'sale_price': salePrice,
        'stock_quantity': stockQuantity,
        'min_stock': minStock,
        'unit': unit,
        'is_active': isActive,
        'is_synthetic': isSynthetic,
        'updated_at': updatedAt.toIso8601String(),
      };
}

class InventoryMovementModel {
  final int id;
  final int productId;
  final String? productName;
  final String movementType;
  final int quantityDelta;
  final int stockBefore;
  final int stockAfter;
  final String? reason;
  final bool isSynthetic;
  final DateTime createdAt;

  const InventoryMovementModel({
    required this.id,
    required this.productId,
    this.productName,
    required this.movementType,
    required this.quantityDelta,
    required this.stockBefore,
    required this.stockAfter,
    this.reason,
    required this.isSynthetic,
    required this.createdAt,
  });

  factory InventoryMovementModel.fromJson(Map<String, dynamic> json) {
    return InventoryMovementModel(
      id: json['id'] as int,
      productId: json['product_id'] as int,
      productName: json['product_name'] as String?,
      movementType: json['movement_type'] as String,
      quantityDelta: json['quantity_delta'] as int,
      stockBefore: json['stock_before'] as int,
      stockAfter: json['stock_after'] as int,
      reason: json['reason'] as String?,
      isSynthetic: json['is_synthetic'] as bool? ?? false,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

