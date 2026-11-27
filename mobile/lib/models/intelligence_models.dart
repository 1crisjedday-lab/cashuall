class DailySalesPoint {
  final String date;
  final double total;
  final int count;

  const DailySalesPoint({
    required this.date,
    required this.total,
    required this.count,
  });

  factory DailySalesPoint.fromJson(Map<String, dynamic> json) {
    return DailySalesPoint(
      date: json['date'] as String,
      total: (json['total'] as num).toDouble(),
      count: json['count'] as int,
    );
  }
}

class TopProductSummary {
  final int productId;
  final String productName;
  final int unitsSold;
  final double revenue;

  const TopProductSummary({
    required this.productId,
    required this.productName,
    required this.unitsSold,
    required this.revenue,
  });

  factory TopProductSummary.fromJson(Map<String, dynamic> json) {
    return TopProductSummary(
      productId: json['product_id'] as int,
      productName: json['product_name'] as String,
      unitsSold: json['units_sold'] as int,
      revenue: (json['revenue'] as num).toDouble(),
    );
  }
}

class DashboardModel {
  final String currency;
  final int totalProducts;
  final int activeProducts;
  final double inventoryValueCost;
  final double inventoryValueSale;
  final double todaySalesTotal;
  final int todaySalesCount;
  final int lowStockCount;
  final int outOfStockCount;
  final List<TopProductSummary> topSellingProducts;
  final List<DailySalesPoint> salesChart7d;
  final List<Map<String, dynamic>> recentMovements;
  final List<String> aiRecommendations;
  final bool hasSyntheticData;

  const DashboardModel({
    required this.currency,
    required this.totalProducts,
    required this.activeProducts,
    required this.inventoryValueCost,
    required this.inventoryValueSale,
    required this.todaySalesTotal,
    required this.todaySalesCount,
    required this.lowStockCount,
    required this.outOfStockCount,
    required this.topSellingProducts,
    required this.salesChart7d,
    required this.recentMovements,
    required this.aiRecommendations,
    required this.hasSyntheticData,
  });

  factory DashboardModel.fromJson(Map<String, dynamic> json) {
    return DashboardModel(
      currency: json['currency'] as String? ?? 'S/',
      totalProducts: json['total_products'] as int? ?? 0,
      activeProducts: json['active_products'] as int? ?? 0,
      inventoryValueCost:
          double.tryParse(json['inventory_value_cost'].toString()) ?? 0.0,
      inventoryValueSale:
          double.tryParse(json['inventory_value_sale'].toString()) ?? 0.0,
      todaySalesTotal:
          double.tryParse(json['today_sales_total'].toString()) ?? 0.0,
      todaySalesCount: json['today_sales_count'] as int? ?? 0,
      lowStockCount: json['low_stock_count'] as int? ?? 0,
      outOfStockCount: json['out_of_stock_count'] as int? ?? 0,
      topSellingProducts: (json['top_selling_products'] as List<dynamic>? ?? [])
          .map((e) => TopProductSummary.fromJson(e as Map<String, dynamic>))
          .toList(),
      salesChart7d: (json['sales_chart_7d'] as List<dynamic>? ?? [])
          .map((e) => DailySalesPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      recentMovements: (json['recent_movements'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>(),
      aiRecommendations: (json['ai_recommendations'] as List<dynamic>? ?? [])
          .cast<String>(),
      hasSyntheticData: json['has_synthetic_data'] as bool? ?? false,
    );
  }
}

class DailyForecastPoint {
  final String date;
  final double predictedQuantity;
  final bool isEstimate;

  const DailyForecastPoint({
    required this.date,
    required this.predictedQuantity,
    required this.isEstimate,
  });

  factory DailyForecastPoint.fromJson(Map<String, dynamic> json) {
    return DailyForecastPoint(
      date: json['date'] as String,
      predictedQuantity: (json['predicted_quantity'] as num).toDouble(),
      isEstimate: json['is_estimate'] as bool? ?? true,
    );
  }
}

class PredictionModel {
  final int productId;
  final String productName;
  final int currentStock;
  final int minStock;
  final String modelUsed;
  final double? baselineMae;
  final double? baselineRmse;
  final double? modelMae;
  final double? modelRmse;
  final double predictedDemand7d;
  final double? daysUntilStockout;
  final int suggestedReorderQty;
  final String trend;
  final String confidenceLevel;
  final String explanation;
  final List<DailyForecastPoint> dailyForecast;
  final bool usesSyntheticData;
  final bool sufficientData;

  const PredictionModel({
    required this.productId,
    required this.productName,
    required this.currentStock,
    required this.minStock,
    required this.modelUsed,
    this.baselineMae,
    this.baselineRmse,
    this.modelMae,
    this.modelRmse,
    required this.predictedDemand7d,
    this.daysUntilStockout,
    required this.suggestedReorderQty,
    required this.trend,
    required this.confidenceLevel,
    required this.explanation,
    required this.dailyForecast,
    required this.usesSyntheticData,
    required this.sufficientData,
  });

  factory PredictionModel.fromJson(Map<String, dynamic> json) {
    return PredictionModel(
      productId: json['product_id'] as int,
      productName: json['product_name'] as String,
      currentStock: json['current_stock'] as int,
      minStock: json['min_stock'] as int,
      modelUsed: json['model_used'] as String,
      baselineMae: (json['baseline_mae'] as num?)?.toDouble(),
      baselineRmse: (json['baseline_rmse'] as num?)?.toDouble(),
      modelMae: (json['model_mae'] as num?)?.toDouble(),
      modelRmse: (json['model_rmse'] as num?)?.toDouble(),
      predictedDemand7d: (json['predicted_demand_7d'] as num).toDouble(),
      daysUntilStockout: (json['days_until_stockout'] as num?)?.toDouble(),
      suggestedReorderQty: json['suggested_reorder_qty'] as int,
      trend: json['trend'] as String,
      confidenceLevel: json['confidence_level'] as String,
      explanation: json['explanation'] as String,
      dailyForecast: (json['daily_forecast'] as List<dynamic>? ?? [])
          .map((e) => DailyForecastPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      usesSyntheticData: json['uses_synthetic_data'] as bool? ?? false,
      sufficientData: json['sufficient_data'] as bool? ?? true,
    );
  }
}

class NotificationModel {
  final int id;
  final int? productId;
  final String alertType;
  final String title;
  final String message;
  final String severity;
  final bool isRead;
  final DateTime createdAt;

  const NotificationModel({
    required this.id,
    this.productId,
    required this.alertType,
    required this.title,
    required this.message,
    required this.severity,
    required this.isRead,
    required this.createdAt,
  });

  factory NotificationModel.fromJson(Map<String, dynamic> json) {
    return NotificationModel(
      id: json['id'] as int,
      productId: json['product_id'] as int?,
      alertType: json['alert_type'] as String,
      title: json['title'] as String,
      message: json['message'] as String,
      severity: json['severity'] as String,
      isRead: json['is_read'] as bool? ?? false,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class ChatMessageModel {
  final int id;
  final int conversationId;
  final String role;
  final String content;
  final DateTime createdAt;

  const ChatMessageModel({
    required this.id,
    required this.conversationId,
    required this.role,
    required this.content,
    required this.createdAt,
  });

  factory ChatMessageModel.fromJson(Map<String, dynamic> json) {
    return ChatMessageModel(
      id: json['id'] as int,
      conversationId: json['conversation_id'] as int,
      role: json['role'] as String,
      content: json['content'] as String,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class ParsedInvoiceItemModel {
  String rawName;
  int? matchedProductId;
  String? matchedProductName;
  int quantity;
  double unitCost;
  double confidence;
  bool needsReview;

  ParsedInvoiceItemModel({
    required this.rawName,
    this.matchedProductId,
    this.matchedProductName,
    required this.quantity,
    required this.unitCost,
    required this.confidence,
    required this.needsReview,
  });

  factory ParsedInvoiceItemModel.fromJson(Map<String, dynamic> json) {
    return ParsedInvoiceItemModel(
      rawName: json['raw_name'] as String,
      matchedProductId: json['matched_product_id'] as int?,
      matchedProductName: json['matched_product_name'] as String?,
      quantity: json['quantity'] as int? ?? 1,
      unitCost: double.tryParse(json['unit_cost'].toString()) ?? 0.0,
      confidence: (json['confidence'] as num?)?.toDouble() ?? 0.5,
      needsReview: json['needs_review'] as bool? ?? true,
    );
  }
}

class InvoiceInterpretModel {
  final String? supplierName;
  final String? invoiceNumber;
  final String? issueDate;
  final String currency;
  final List<ParsedInvoiceItemModel> items;
  final double? totalDetected;
  final List<String> warnings;
  final String mode;

  const InvoiceInterpretModel({
    this.supplierName,
    this.invoiceNumber,
    this.issueDate,
    required this.currency,
    required this.items,
    this.totalDetected,
    required this.warnings,
    required this.mode,
  });

  factory InvoiceInterpretModel.fromJson(Map<String, dynamic> json) {
    return InvoiceInterpretModel(
      supplierName: json['supplier_name'] as String?,
      invoiceNumber: json['invoice_number'] as String?,
      issueDate: json['issue_date'] as String?,
      currency: json['currency'] as String? ?? 'S/',
      items: (json['items'] as List<dynamic>? ?? [])
          .map((e) => ParsedInvoiceItemModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      totalDetected: json['total_detected'] != null
          ? double.tryParse(json['total_detected'].toString())
          : null,
      warnings: (json['warnings'] as List<dynamic>? ?? []).cast<String>(),
      mode: json['mode'] as String? ?? 'unknown',
    );
  }
}

class ReportsSummaryModel {
  final String period;
  final String startDate;
  final String endDate;
  final String currency;
  final double salesTotal;
  final int salesCount;
  final double purchasesTotal;
  final int purchasesCount;
  final double inventoryValueCost;
  final double inventoryValueSale;
  final List<DailySalesPoint> salesSeries;
  final List<TopProductSummary> topProducts;
  final List<Map<String, dynamic>> lowRotationProducts;

  const ReportsSummaryModel({
    required this.period,
    required this.startDate,
    required this.endDate,
    required this.currency,
    required this.salesTotal,
    required this.salesCount,
    required this.purchasesTotal,
    required this.purchasesCount,
    required this.inventoryValueCost,
    required this.inventoryValueSale,
    required this.salesSeries,
    required this.topProducts,
    required this.lowRotationProducts,
  });

  factory ReportsSummaryModel.fromJson(Map<String, dynamic> json) {
    return ReportsSummaryModel(
      period: json['period'] as String,
      startDate: json['start_date'] as String,
      endDate: json['end_date'] as String,
      currency: json['currency'] as String? ?? 'S/',
      salesTotal: double.tryParse(json['sales_total'].toString()) ?? 0.0,
      salesCount: json['sales_count'] as int? ?? 0,
      purchasesTotal: double.tryParse(json['purchases_total'].toString()) ?? 0.0,
      purchasesCount: json['purchases_count'] as int? ?? 0,
      inventoryValueCost:
          double.tryParse(json['inventory_value_cost'].toString()) ?? 0.0,
      inventoryValueSale:
          double.tryParse(json['inventory_value_sale'].toString()) ?? 0.0,
      salesSeries: (json['sales_series'] as List<dynamic>? ?? [])
          .map((e) => DailySalesPoint.fromJson(e as Map<String, dynamic>))
          .toList(),
      topProducts: (json['top_products'] as List<dynamic>? ?? [])
          .map((e) => TopProductSummary.fromJson(e as Map<String, dynamic>))
          .toList(),
      lowRotationProducts: (json['low_rotation_products'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>(),
    );
  }
}

