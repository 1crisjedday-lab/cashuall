import 'dart:convert';
import 'dart:typed_data';

import 'package:share_plus/share_plus.dart';

Future<void> shareInventoryCsv(String csv, {String? shareText}) async {
  final bytes = Uint8List.fromList(utf8.encode(csv));
  await Share.shareXFiles(
    [
      XFile.fromData(
        bytes,
        mimeType: 'text/csv',
        name: 'inventario_reporte.csv',
      ),
    ],
    text: shareText,
    fileNameOverrides: ['inventario_reporte.csv'],
  );
}
