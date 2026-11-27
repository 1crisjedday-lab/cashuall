import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../models/auth_models.dart';
import '../../../providers/auth_provider.dart';
import '../../../widgets/app_card.dart';

class BusinessSettingsScreen extends ConsumerStatefulWidget {
  const BusinessSettingsScreen({super.key});

  @override
  ConsumerState<BusinessSettingsScreen> createState() =>
      _BusinessSettingsScreenState();
}

class _BusinessSettingsScreenState
    extends ConsumerState<BusinessSettingsScreen> {
  final _nameCtrl = TextEditingController();
  final _rucCtrl = TextEditingController();
  final _addrCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  bool _allowNegativeStock = false;
  bool _saving = false;
  List<BusinessMemberModel> _members = [];

  @override
  void initState() {
    super.initState();
    final biz = ref.read(authProvider).session?.business;
    if (biz != null) {
      _nameCtrl.text = biz.name;
      _rucCtrl.text = biz.ruc ?? '';
      _addrCtrl.text = biz.address ?? '';
      _phoneCtrl.text = biz.phone ?? '';
      _allowNegativeStock = biz.allowNegativeStock;
    }
    _loadMembers();
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _rucCtrl.dispose();
    _addrCtrl.dispose();
    _phoneCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadMembers() async {
    try {
      final list = await ref.read(authRepositoryProvider).listMembers();
      if (mounted) setState(() => _members = list);
    } catch (_) {}
  }

  Future<void> _saveBusiness() async {
    setState(() => _saving = true);
    try {
      await ref.read(authRepositoryProvider).updateBusiness({
        'name': _nameCtrl.text.trim(),
        'ruc': _rucCtrl.text.trim().isEmpty ? null : _rucCtrl.text.trim(),
        'address': _addrCtrl.text.trim().isEmpty ? null : _addrCtrl.text.trim(),
        'phone': _phoneCtrl.text.trim().isEmpty ? null : _phoneCtrl.text.trim(),
        'allow_negative_stock': _allowNegativeStock,
      });
      await ref.read(authProvider.notifier).refreshSession();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Configuración guardada.')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _addWorkerDialog() async {
    final nameCtrl = TextEditingController();
    final emailCtrl = TextEditingController();
    final passCtrl = TextEditingController();
    String role = 'worker';

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Agregar miembro al negocio'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
                controller: nameCtrl,
                decoration: const InputDecoration(labelText: 'Nombre completo')),
            const SizedBox(height: 8),
            TextField(
                controller: emailCtrl,
                decoration: const InputDecoration(labelText: 'Correo')),
            const SizedBox(height: 8),
            TextField(
                controller: passCtrl,
                obscureText: true,
                decoration: const InputDecoration(labelText: 'Contraseña inicial')),
            const SizedBox(height: 8),
            DropdownButtonFormField<String>(
              value: role,
              decoration: const InputDecoration(labelText: 'Rol'),
              items: const [
                DropdownMenuItem(value: 'worker', child: Text('Trabajador')),
                DropdownMenuItem(value: 'admin', child: Text('Administrador')),
              ],
              onChanged: (v) => role = v ?? 'worker',
            ),
          ],
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: const Text('Cancelar')),
          FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: const Text('Agregar')),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ref.read(authRepositoryProvider).addMember(
            email: emailCtrl.text.trim(),
            fullName: nameCtrl.text.trim(),
            password: passCtrl.text,
            role: role,
          );
      await _loadMembers();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isAdmin = ref.watch(authProvider).session?.isAdmin ?? false;

    return Scaffold(
      appBar: AppBar(title: const Text('Configuración del negocio')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          AppCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Text('Información general',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                const SizedBox(height: 12),
                TextField(
                  controller: _nameCtrl,
                  enabled: isAdmin,
                  decoration: const InputDecoration(labelText: 'Nombre comercial'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _rucCtrl,
                  enabled: isAdmin,
                  decoration: const InputDecoration(labelText: 'RUC'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _addrCtrl,
                  enabled: isAdmin,
                  decoration: const InputDecoration(labelText: 'Dirección'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: _phoneCtrl,
                  enabled: isAdmin,
                  decoration: const InputDecoration(labelText: 'Teléfono'),
                ),
                const SizedBox(height: 10),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Permitir ventas sin stock'),
                  subtitle: const Text(
                      'Por defecto se bloquean ventas mayores al stock disponible.'),
                  value: _allowNegativeStock,
                  onChanged: isAdmin
                      ? (v) => setState(() => _allowNegativeStock = v)
                      : null,
                ),
                if (isAdmin) ...[
                  const SizedBox(height: 10),
                  FilledButton(
                    onPressed: _saving ? null : _saveBusiness,
                    child: Text(_saving ? 'Guardando...' : 'Guardar configuración'),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 14),
          AppCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text('Equipo del negocio',
                        style:
                            TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                    if (isAdmin)
                      TextButton.icon(
                        onPressed: _addWorkerDialog,
                        icon: const Icon(Icons.person_add_alt_1, size: 18),
                        label: const Text('Agregar'),
                      ),
                  ],
                ),
                ..._members.map(
                  (m) => ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: const CircleAvatar(child: Icon(Icons.person)),
                    title: Text(m.fullName),
                    subtitle: Text(m.email),
                    trailing: Chip(
                      label: Text(m.role == 'admin' ? 'Admin' : 'Trabajador'),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

