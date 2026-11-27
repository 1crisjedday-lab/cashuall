import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../providers/app_providers.dart';
import '../../../providers/auth_provider.dart';
import '../../../widgets/app_card.dart';
import '../../../widgets/kpi_card.dart';
import '../../../widgets/offline_sync_banner.dart';
import '../../../widgets/sales_bar_chart.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(authProvider).session;
    final dashAsync = ref.watch(dashboardProvider);
    final unreadCount = ref
            .watch(notificationsProvider)
            .valueOrNull
            ?.where((n) => !n.isRead)
            .length ??
        0;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              session?.business.name ?? 'Mi Negocio',
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            Text(
              'Hola, ${session?.user.fullName ?? ''}',
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w400,
                color: AppTheme.textSecondary,
              ),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Escanear producto',
            onPressed: () => context.push('/scanner'),
            icon: const Icon(Icons.qr_code_scanner_rounded),
          ),
          Stack(
            children: [
              IconButton(
                tooltip: 'Notificaciones',
                onPressed: () => context.push('/notifications'),
                icon: const Icon(Icons.notifications_outlined),
              ),
              if (unreadCount > 0)
                Positioned(
                  right: 8,
                  top: 8,
                  child: Container(
                    padding: const EdgeInsets.all(4),
                    decoration: const BoxDecoration(
                      color: AppTheme.dangerRed,
                      shape: BoxShape.circle,
                    ),
                    child: Text(
                      unreadCount > 9 ? '9+' : '$unreadCount',
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 10,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(dashboardProvider);
          ref.invalidate(notificationsProvider);
        },
        child: dashAsync.when(
          loading: () => const Center(child: CircularProgressIndicator()),
          error: (err, _) => ListView(
            padding: const EdgeInsets.all(20),
            children: [
              const OfflineSyncBanner(),
              AppCard(
                child: Column(
                  children: [
                    const Icon(Icons.cloud_off, size: 40, color: AppTheme.warningAmber),
                    const SizedBox(height: 10),
                    Text(err.toString(), textAlign: TextAlign.center),
                    const SizedBox(height: 12),
                    OutlinedButton(
                      onPressed: () => ref.invalidate(dashboardProvider),
                      child: const Text('Reintentar'),
                    ),
                  ],
                ),
              ),
            ],
          ),
          data: (dash) => ListView(
            padding: const EdgeInsets.all(16),
            children: [
              const OfflineSyncBanner(),
              if (dash.hasSyntheticData)
                Container(
                  margin: const EdgeInsets.only(bottom: 12),
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                  decoration: BoxDecoration(
                    color: AppTheme.emeraldLight.withValues(alpha: 0.55),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Row(
                    children: [
                      Icon(Icons.info_outline, size: 18, color: AppTheme.emeraldDark),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Este negocio incluye registros sintéticos de demostración.',
                          style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                ),
              GridView.count(
                crossAxisCount: 2,
                crossAxisSpacing: 12,
                mainAxisSpacing: 12,
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                childAspectRatio: 1.22,
                children: [
                  KpiCard(
                    label: 'Ventas de hoy',
                    value: AppFormatters.currency(dash.todaySalesTotal,
                        symbol: dash.currency),
                    subtitle: '${dash.todaySalesCount} operación(es)',
                    icon: Icons.point_of_sale_rounded,
                    onTap: () => context.go('/sales'),
                  ),
                  KpiCard(
                    label: 'Valor inventario',
                    value: AppFormatters.currency(dash.inventoryValueCost,
                        symbol: dash.currency),
                    subtitle: '${dash.activeProducts} productos activos',
                    icon: Icons.inventory_2_outlined,
                    accentColor: AppTheme.tealAccent,
                    onTap: () => context.go('/inventory'),
                  ),
                  KpiCard(
                    label: 'Pocas existencias',
                    value: '${dash.lowStockCount}',
                    subtitle: 'Stock bajo mínimo',
                    icon: Icons.warning_amber_rounded,
                    accentColor: AppTheme.warningAmber,
                    onTap: () {
                      ref.read(inventoryFilterProvider.notifier).state =
                          const InventoryFilter(lowStockOnly: true);
                      context.go('/inventory');
                    },
                  ),
                  KpiCard(
                    label: 'Agotados',
                    value: '${dash.outOfStockCount}',
                    subtitle: 'Requieren compra',
                    icon: Icons.remove_shopping_cart_outlined,
                    accentColor: AppTheme.dangerRed,
                    onTap: () => context.push('/purchases'),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'Ventas últimos 7 días',
                          style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                        ),
                        TextButton(
                          onPressed: () => context.push('/reports'),
                          child: const Text('Ver reportes'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    SalesBarChart(
                      points: dash.salesChart7d,
                      currency: dash.currency,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              AppCard(
                color: AppTheme.emeraldLight.withValues(alpha: 0.35),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.auto_awesome, color: AppTheme.emeraldDark),
                        const SizedBox(width: 8),
                        const Expanded(
                          child: Text(
                            'Recomendaciones IA',
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                        TextButton(
                          onPressed: () => context.push('/assistant'),
                          child: const Text('Preguntar'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    ...dash.aiRecommendations.map(
                      (rec) => Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text('• ',
                                style: TextStyle(fontWeight: FontWeight.bold)),
                            Expanded(
                              child: Text(rec, style: const TextStyle(fontSize: 13.5)),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Productos más vendidos (30 días)',
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 10),
                    if (dash.topSellingProducts.isEmpty)
                      const Text(
                        'Aún no hay ventas registradas.',
                        style: TextStyle(color: AppTheme.textSecondary),
                      )
                    else
                      ...dash.topSellingProducts.map(
                        (p) => ListTile(
                          contentPadding: EdgeInsets.zero,
                          dense: true,
                          title: Text(p.productName,
                              style: const TextStyle(fontWeight: FontWeight.w600)),
                          subtitle: Text('${p.unitsSold} unidades vendidas'),
                          trailing: Text(
                            AppFormatters.currency(p.revenue, symbol: dash.currency),
                            style: const TextStyle(
                              fontWeight: FontWeight.w700,
                              color: AppTheme.emeraldDark,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              AppCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Movimientos recientes',
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 8),
                    if (dash.recentMovements.isEmpty)
                      const Text(
                        'Sin movimientos recientes.',
                        style: TextStyle(color: AppTheme.textSecondary),
                      )
                    else
                      ...dash.recentMovements.take(5).map((m) {
                        final delta = m['quantity_delta'] as int? ?? 0;
                        final positive = delta >= 0;
                        return ListTile(
                          contentPadding: EdgeInsets.zero,
                          dense: true,
                          leading: CircleAvatar(
                            radius: 16,
                            backgroundColor: (positive
                                    ? AppTheme.emeraldPrimary
                                    : AppTheme.warningAmber)
                                .withValues(alpha: 0.14),
                            child: Icon(
                              positive ? Icons.arrow_upward : Icons.arrow_downward,
                              size: 16,
                              color: positive
                                  ? AppTheme.emeraldDark
                                  : AppTheme.warningAmber,
                            ),
                          ),
                          title: Text(m['product_name']?.toString() ?? ''),
                          subtitle: Text(m['reason']?.toString() ?? ''),
                          trailing: Text(
                            positive ? '+$delta' : '$delta',
                            style: TextStyle(
                              fontWeight: FontWeight.w700,
                              color: positive
                                  ? AppTheme.emeraldDark
                                  : AppTheme.dangerRed,
                            ),
                          ),
                        );
                      }),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

