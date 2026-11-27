import 'package:intl/intl.dart';

class AppFormatters {
  AppFormatters._();

  static String currency(num amount, {String symbol = 'S/'}) {
    final formatted = NumberFormat('#,##0.00', 'es_PE').format(amount);
    return '$symbol $formatted';
  }

  static String shortDate(DateTime dt) {
    return DateFormat('dd/MM/yyyy', 'es_PE').format(dt.toLocal());
  }

  static String dateTime(DateTime dt) {
    return DateFormat('dd/MM/yyyy HH:mm', 'es_PE').format(dt.toLocal());
  }
}

