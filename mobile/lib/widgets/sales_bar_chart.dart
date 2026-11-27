import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';
import '../models/intelligence_models.dart';

class SalesBarChart extends StatelessWidget {
  final List<DailySalesPoint> points;
  final String currency;

  const SalesBarChart({
    super.key,
    required this.points,
    this.currency = 'S/',
  });

  @override
  Widget build(BuildContext context) {
    if (points.isEmpty) {
      return const SizedBox(
        height: 160,
        child: Center(
          child: Text(
            'Aún no hay ventas suficientes para graficar.',
            style: TextStyle(color: AppTheme.textSecondary),
          ),
        ),
      );
    }

    final maxY = points
        .map((p) => p.total)
        .fold<double>(0.0, (a, b) => a > b ? a : b);
    final safeMaxY = maxY <= 0 ? 10.0 : maxY * 1.25;

    return SizedBox(
      height: 190,
      child: BarChart(
        BarChartData(
          maxY: safeMaxY,
          borderData: FlBorderData(show: false),
          gridData: FlGridData(
            show: true,
            drawVerticalLine: false,
            getDrawingHorizontalLine: (_) => const FlLine(
              color: AppTheme.borderGray,
              strokeWidth: 1,
            ),
          ),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            rightTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            leftTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 42,
                getTitlesWidget: (val, _) => Text(
                  val.toInt().toString(),
                  style: const TextStyle(fontSize: 10, color: AppTheme.textSecondary),
                ),
              ),
            ),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                getTitlesWidget: (val, _) {
                  final idx = val.toInt();
                  if (idx < 0 || idx >= points.length) return const SizedBox.shrink();
                  final d = points[idx].date;
                  final label = d.length >= 10 ? '${d.substring(8, 10)}/${d.substring(5, 7)}' : d;
                  return Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(
                      label,
                      style: const TextStyle(fontSize: 10, color: AppTheme.textSecondary),
                    ),
                  );
                },
              ),
            ),
          ),
          barGroups: List.generate(points.length, (i) {
            return BarChartGroupData(
              x: i,
              barRods: [
                BarChartRodData(
                  toY: points[i].total,
                  width: 16,
                  color: AppTheme.emeraldPrimary,
                  borderRadius: const BorderRadius.vertical(top: Radius.circular(6)),
                ),
              ],
            );
          }),
        ),
      ),
    );
  }
}

