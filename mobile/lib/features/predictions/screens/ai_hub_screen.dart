import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../widgets/app_card.dart';

class AiHubScreen extends StatelessWidget {
  const AiHubScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Inteligencia IA')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _AiModuleTile(
            icon: Icons.smart_toy_outlined,
            color: AppTheme.emeraldPrimary,
            title: 'Asistente Virtual Gemini',
            subtitle:
                'Consulta tu stock, productos por agotarse, ventas del día y rotación en lenguaje natural.',
            onTap: () => context.push('/assistant'),
          ),
          const SizedBox(height: 12),
          _AiModuleTile(
            icon: Icons.trending_up_rounded,
            color: AppTheme.tealAccent,
            title: 'Predicción de Demanda (ML)',
            subtitle:
                'Estimación de demanda a 7 días con Scikit-learn, métricas MAE/RMSE y alertas de reposición.',
            onTap: () => context.push('/predictions'),
          ),
          const SizedBox(height: 12),
          _AiModuleTile(
            icon: Icons.document_scanner_outlined,
            color: AppTheme.warningAmber,
            title: 'Lector Inteligente de Facturas',
            subtitle:
                'Pega el texto de una boleta o factura e interpreta sus ítems con IA antes de registrar la compra.',
            onTap: () => context.push('/invoice-scanner'),
          ),
          const SizedBox(height: 12),
          _AiModuleTile(
            icon: Icons.bar_chart_rounded,
            color: const Color(0xFF0284C7),
            title: 'Reportes y Estadísticas',
            subtitle:
                'Ventas diarias, semanales y mensuales, menor rotación y exportación CSV.',
            onTap: () => context.push('/reports'),
          ),
        ],
      ),
    );
  }
}

class _AiModuleTile extends StatelessWidget {
  final IconData icon;
  final Color color;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  const _AiModuleTile({
    required this.icon,
    required this.color,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return AppCard(
      onTap: onTap,
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: color.withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(16),
            ),
            child: Icon(icon, color: color, size: 28),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title,
                    style: const TextStyle(
                        fontSize: 16, fontWeight: FontWeight.w700)),
                const SizedBox(height: 4),
                Text(subtitle,
                    style: const TextStyle(
                        fontSize: 13, color: AppTheme.textSecondary)),
              ],
            ),
          ),
          const Icon(Icons.chevron_right_rounded),
        ],
      ),
    );
  }
}
