import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/theme/app_theme.dart';
import '../providers/app_providers.dart';

class OfflineSyncBanner extends ConsumerStatefulWidget {
  const OfflineSyncBanner({super.key});

  @override
  ConsumerState<OfflineSyncBanner> createState() => _OfflineSyncBannerState();
}

class _OfflineSyncBannerState extends ConsumerState<OfflineSyncBanner> {
  bool _syncing = false;

  Future<void> _syncNow() async {
    setState(() => _syncing = true);
    try {
      final res = await ref.read(intelligenceRepositoryProvider).syncPendingOperations();
      ref.invalidate(pendingOperationsCountProvider);
      ref.invalidate(productsProvider);
      ref.invalidate(dashboardProvider);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              'Sincronización: ${res.applied} aplicadas, ${res.duplicates} duplicadas, ${res.conflicts} conflictos.',
            ),
          ),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error al sincronizar: $e')),
        );
      }
    } finally {
      if (mounted) setState(() => _syncing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isOnline = ref.watch(connectivityProvider).valueOrNull ?? true;
    final pendingCount = ref.watch(pendingOperationsCountProvider).valueOrNull ?? 0;

    if (isOnline && pendingCount == 0) return const SizedBox.shrink();

    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: isOnline
            ? AppTheme.emeraldLight.withValues(alpha: 0.7)
            : AppTheme.warningAmber.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(
          color: isOnline ? AppTheme.emeraldPrimary : AppTheme.warningAmber,
        ),
      ),
      child: Row(
        children: [
          Icon(
            isOnline ? Icons.cloud_upload_outlined : Icons.wifi_off_rounded,
            color: isOnline ? AppTheme.emeraldDark : AppTheme.warningAmber,
            size: 20,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              isOnline
                  ? '$pendingCount operación(es) pendiente(s) de sincronizar.'
                  : 'Sin conexión. Las ventas/compras se guardarán localmente ($pendingCount pendiente(s)).',
              style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
            ),
          ),
          if (isOnline && pendingCount > 0)
            TextButton(
              onPressed: _syncing ? null : _syncNow,
              child: Text(_syncing ? 'Sincronizando...' : 'Sincronizar'),
            ),
        ],
      ),
    );
  }
}

