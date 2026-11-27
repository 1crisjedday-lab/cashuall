import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../providers/app_providers.dart';
import '../../../widgets/app_card.dart';
import '../../../widgets/kpi_card.dart';
import '../../../widgets/sales_bar_chart.dart';

class ReportsScreen extends ConsumerStatefulWidget {
  const ReportsScreen({super.key});

  @override
  ConsumerState<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends ConsumerState<ReportsScreen> {
  bool _exporting = false;

  Future<void> _exportCsv() async {
    setState(() => _exporting = true);
    try {
      final csv =
          await ref.read(intelligenceRepositoryProvider).downloadInventoryCsv();
      final dir = await getTemporaryDirectory();
      final file = File('${dir.path}/inventario_reporte.csv');
      await file.writeAsString(csv);
      await Share.shareXFiles(
        [XFile(file.path)],
        text: 'Reporte de Inventario - Inventario IA',
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('Error al exportar: $e')));
      }
    } finally {
      if (mounted) setState(() => _exporting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final period = ref.watch(reportsPeriodProvider);
    final summaryAsync = ref.watch(reportsSummaryProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Reportes y estadísticas'),
        actions: [
          IconButton(
            tooltip: 'Exportar inventario CSV',
            onPressed: _exporting ? null : _exportCsv,
            icon: const Icon(Icons.download_rounded),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 10, 16, 4),
            child: SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'daily', label: Text('Diario')),
                ButtonSegment(value: 'weekly', label: Text('Semanal')),
                ButtonSegment(value: 'monthly', label: Text('Mensual')),
              ],
              selected: {period},
              onSelectionChanged: (s) {
                ref.read(reportsPeriodProvider.notifier).state = s.first;
              },
            ),
          ),
          Expanded(
            child: summaryAsync.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => Center(child: Text(e.toString())),
              data: (rep) => ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Text(
                    'Periodo: ${rep.startDate} al ${rep.endDate}',
                    style: const TextStyle(color: AppTheme.textSecondary),
                  ),
                  const SizedBox(height: 10),
                  GridView.count(
                    crossAxisCount: 2,
                    crossAxisSpacing: 12,
                    mainAxisSpacing: 12,
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    childAspectRatio: 1.3,
                    children: [
                      KpiCard(
                        label: 'Total ventas',
                        value: AppFormatters.currency(rep.salesTotal,
                            symbol: rep.currency),
                        subtitle: '${rep.salesCount} venta(s)',
                        icon: Icons.trending_up_rounded,
                      ),
                      KpiCard(
                        label: 'Total compras',
                        value: AppFormatters.currency(rep.purchasesTotal,
                            symbol: rep.currency),
                        subtitle: '${rep.purchasesCount} compra(s)',
                        icon: Icons.shopping_bag_outlined,
                        accentColor: AppTheme.tealAccent,
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  AppCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Comportamiento de ventas',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        const SizedBox(height: 10),
                        SalesBarChart(
                            points: rep.salesSeries, currency: rep.currency),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),
                  AppCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Productos más vendidos',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        const SizedBox(height: 8),
                        if (rep.topProducts.isEmpty)
                          const Text('Sin ventas en este periodo.')
                        else
                          ...rep.topProducts.map(
                            (p) => ListTile(
                              dense: true,
                              contentPadding: EdgeInsets.zero,
                              title: Text(p.productName),
                              subtitle: Text('${p.unitsSold} unidades'),
                              trailing: Text(
                                AppFormatters.currency(p.revenue,
                                    symbol: rep.currency),
                                style: const TextStyle(
                                    fontWeight: FontWeight.bold,
                                    color: AppTheme.emeraldDark),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),
                  AppCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text('Productos con menor rotación',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        const SizedBox(height: 8),
                        ...rep.lowRotationProducts.take(6).map(
                              (item) => ListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                title: Text(item['product_name'].toString()),
                                subtitle: Text(
                                    'Stock: ${item['stock_quantity']} • Vendidos: ${item['units_sold']}'),
                              ),
                            ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

