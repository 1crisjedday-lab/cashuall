import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../models/intelligence_models.dart';
import '../../../providers/app_providers.dart';
import '../../../widgets/app_card.dart';

class PredictionsScreen extends ConsumerStatefulWidget {
  const PredictionsScreen({super.key});

  @override
  ConsumerState<PredictionsScreen> createState() => _PredictionsScreenState();
}

class _PredictionsScreenState extends ConsumerState<PredictionsScreen> {
  bool _generating = false;

  Future<void> _regenerate() async {
    setState(() => _generating = true);
    try {
      await ref.read(intelligenceRepositoryProvider).getPredictions(generate: true);
      ref.invalidate(predictionsProvider);
      ref.invalidate(notificationsProvider);
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _generating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final predsAsync = ref.watch(predictionsProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Predicción de demanda'),
        actions: [
          TextButton.icon(
            onPressed: _generating ? null : _regenerate,
            icon: const Icon(Icons.refresh_rounded, size: 18),
            label: Text(_generating ? 'Calculando...' : 'Recalcular'),
          ),
        ],
      ),
      body: predsAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text(e.toString())),
        data: (list) {
          if (list.isEmpty) {
            return const Center(
              child: Text('No hay productos activos para predecir demanda.'),
            );
          }
          return ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: list.length,
            separatorBuilder: (_, __) => const SizedBox(height: 12),
            itemBuilder: (_, i) => _PredictionCard(item: list[i]),
          );
        },
      ),
    );
  }
}

class _PredictionCard extends StatelessWidget {
  final PredictionModel item;

  const _PredictionCard({required this.item});

  @override
  Widget build(BuildContext context) {
    final confColor = switch (item.confidenceLevel) {
      'high' => AppTheme.emeraldPrimary,
      'medium' => AppTheme.tealAccent,
      'low' => AppTheme.warningAmber,
      _ => AppTheme.textSecondary,
    };

    final confLabel = switch (item.confidenceLevel) {
      'high' => 'Confianza alta',
      'medium' => 'Confianza media',
      'low' => 'Confianza baja',
      _ => 'Datos insuficientes',
    };

    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  item.productName,
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: confColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  confLabel,
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: confColor,
                  ),
                ),
              ),
            ],
          ),
          if (item.usesSyntheticData)
            const Padding(
              padding: EdgeInsets.only(top: 4),
              child: Text(
                'Basado en datos de demostración sintéticos',
                style: TextStyle(
                  fontSize: 11.5,
                  fontWeight: FontWeight.w600,
                  color: AppTheme.warningAmber,
                ),
              ),
            ),
          const SizedBox(height: 8),
          if (item.sufficientData) ...[
            Row(
              children: [
                _MiniStat('Stock actual', '${item.currentStock} u.'),
                _MiniStat('Demanda est. 7d', '${item.predictedDemand7d.toStringAsFixed(1)} u.'),
                _MiniStat('Sugerido reponer', '${item.suggestedReorderQty} u.'),
              ],
            ),
            const SizedBox(height: 10),
            if (item.dailyForecast.isNotEmpty)
              SizedBox(
                height: 110,
                child: LineChart(
                  LineChartData(
                    gridData: const FlGridData(show: false),
                    titlesData: const FlTitlesData(show: false),
                    borderData: FlBorderData(show: false),
                    lineBarsData: [
                      LineChartBarData(
                        isCurved: true,
                        color: AppTheme.emeraldPrimary,
                        barWidth: 3,
                        dotData: const FlDotData(show: true),
                        spots: List.generate(
                          item.dailyForecast.length,
                          (idx) => FlSpot(
                            idx.toDouble(),
                            item.dailyForecast[idx].predictedQuantity,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            if (item.modelMae != null && item.baselineMae != null)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(
                  'Modelo: ${item.modelUsed} | MAE: ${item.modelMae!.toStringAsFixed(2)} (Base: ${item.baselineMae!.toStringAsFixed(2)}) | RMSE: ${(item.modelRmse ?? 0).toStringAsFixed(2)}',
                  style: const TextStyle(fontSize: 11.5, color: AppTheme.textSecondary),
                ),
              ),
          ],
          const SizedBox(height: 8),
          Text(
            item.explanation,
            style: const TextStyle(fontSize: 13),
          ),
        ],
      ),
    );
  }
}

class _MiniStat extends StatelessWidget {
  final String label;
  final String value;
  const _MiniStat(this.label, this.value);

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        margin: const EdgeInsets.only(right: 6),
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
          color: AppTheme.subtleGray,
          borderRadius: BorderRadius.circular(10),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(label,
                style: const TextStyle(fontSize: 11, color: AppTheme.textSecondary)),
            const SizedBox(height: 2),
            Text(value,
                style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700)),
          ],
        ),
      ),
    );
  }
}

