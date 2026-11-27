import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../providers/app_providers.dart';
import '../../../widgets/app_card.dart';
import '../../../widgets/empty_state_view.dart';

class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final notifsAsync = ref.watch(notificationsProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Centro de notificaciones'),
        actions: [
          TextButton(
            onPressed: () async {
              await ref
                  .read(intelligenceRepositoryProvider)
                  .markAllNotificationsRead();
              ref.invalidate(notificationsProvider);
            },
            child: const Text('Marcar todas'),
          ),
        ],
      ),
      body: notifsAsync.when(
        loading: () => const Center(child: CircularProgressIndicator()),
        error: (e, _) => Center(child: Text(e.toString())),
        data: (list) {
          if (list.isEmpty) {
            return const EmptyStateView(
              icon: Icons.notifications_none_rounded,
              title: 'Sin alertas pendientes',
              message:
                  'Aquí verás avisos de stock bajo, productos agotados y sugerencias de reposición.',
            );
          }
          return RefreshIndicator(
            onRefresh: () async => ref.invalidate(notificationsProvider),
            child: ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: list.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (_, i) {
                final n = list[i];
                final color = n.severity == 'critical'
                    ? AppTheme.dangerRed
                    : (n.severity == 'warning'
                        ? AppTheme.warningAmber
                        : AppTheme.emeraldPrimary);
                return AppCard(
                  color: n.isRead
                      ? AppTheme.cardBg
                      : color.withValues(alpha: 0.06),
                  onTap: () async {
                    if (!n.isRead) {
                      await ref
                          .read(intelligenceRepositoryProvider)
                          .markNotificationRead(n.id);
                      ref.invalidate(notificationsProvider);
                    }
                  },
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.notifications_active_outlined, color: color),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              n.title,
                              style: TextStyle(
                                fontWeight:
                                    n.isRead ? FontWeight.w600 : FontWeight.w800,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(n.message, style: const TextStyle(fontSize: 13)),
                            const SizedBox(height: 4),
                            Text(
                              AppFormatters.dateTime(n.createdAt),
                              style: const TextStyle(
                                fontSize: 11,
                                color: AppTheme.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
          );
        },
      ),
    );
  }
}

