import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'package:inventario_ia/features/auth/screens/forgot_password_screen.dart';
import 'package:inventario_ia/features/auth/screens/login_screen.dart';
import 'package:inventario_ia/features/invoices/screens/invoice_scanner_screen.dart';
import 'package:inventario_ia/models/auth_models.dart';
import 'package:inventario_ia/models/inventory_models.dart';
import 'package:inventario_ia/providers/app_providers.dart';
import 'package:inventario_ia/providers/auth_provider.dart';
import 'package:inventario_ia/repositories/auth_repository.dart';
import 'package:inventario_ia/widgets/empty_state_view.dart';
import 'package:inventario_ia/widgets/kpi_card.dart';

class _FakeAuthRepository extends AuthRepository {
  ForgotPasswordResult forgotResult = const ForgotPasswordResult(
    message:
        'Si el correo está registrado, recibirás un código de recuperación.',
  );
  String? forgotEmail;
  bool resetCalled = false;
  String? resetToken;
  String? resetNewPassword;

  @override
  Future<AuthSession?> restoreSession() async => null;

  @override
  Future<ForgotPasswordResult> forgotPassword(String email) async {
    forgotEmail = email;
    return forgotResult;
  }

  @override
  Future<void> resetPassword({
    required String email,
    required String resetToken,
    required String newPassword,
  }) async {
    resetCalled = true;
    this.resetToken = resetToken;
    resetNewPassword = newPassword;
  }
}

Widget _appWithRouter(GoRouter router, {required AuthRepository repository}) {
  return ProviderScope(
    overrides: [authRepositoryProvider.overrideWithValue(repository)],
    child: MaterialApp.router(routerConfig: router),
  );
}

void main() {
  testWidgets(
      'LoginScreen muestra errores de validación con el formulario vacío',
      (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          authRepositoryProvider.overrideWithValue(_FakeAuthRepository()),
        ],
        child: const MaterialApp(home: LoginScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Iniciar sesión'), findsOneWidget);
    await tester.tap(find.text('Ingresar'));
    await tester.pumpAndSettle();

    expect(find.text('Ingresa un correo válido'), findsOneWidget);
    expect(find.text('Ingresa tu contraseña'), findsOneWidget);
  });

  testWidgets(
      'ForgotPasswordScreen muestra preview de desarrollo y completa el reset',
      (tester) async {
    final repository = _FakeAuthRepository()
      ..forgotResult = const ForgotPasswordResult(
        message:
            'Si el correo está registrado, recibirás un código de recuperación.',
        resetTokenPreview: 'ABC123',
      );
    final router = GoRouter(
      routes: [
        GoRoute(
          path: '/',
          builder: (context, state) => Scaffold(
            body: ElevatedButton(
              onPressed: () => context.push('/forgot-password'),
              child: const Text('Recuperar'),
            ),
          ),
        ),
        GoRoute(
          path: '/forgot-password',
          builder: (context, state) => const ForgotPasswordScreen(),
        ),
      ],
    );

    await tester.pumpWidget(_appWithRouter(router, repository: repository));
    await tester.tap(find.text('Recuperar'));
    await tester.pumpAndSettle();

    await tester.enterText(
      find.widgetWithText(TextField, 'Correo electrónico'),
      'admin@bodega.pe',
    );
    await tester.tap(find.text('Solicitar código'));
    await tester.pumpAndSettle();

    expect(repository.forgotEmail, 'admin@bodega.pe');
    expect(
      find.text(
          'Código generado en modo desarrollo y cargado automáticamente.'),
      findsOneWidget,
    );
    final tokenField = tester.widget<TextField>(
      find.widgetWithText(TextField, 'Código de recuperación'),
    );
    expect(tokenField.controller!.text, 'ABC123');

    await tester.enterText(
      find.widgetWithText(TextField, 'Nueva contraseña (mín. 6 caracteres)'),
      'NuevaClave123',
    );
    await tester.tap(find.text('Restablecer contraseña'));
    await tester.pumpAndSettle();

    expect(repository.resetCalled, isTrue);
    expect(repository.resetToken, 'ABC123');
    expect(repository.resetNewPassword, 'NuevaClave123');
    expect(find.text('Recuperar'), findsOneWidget);
  });

  testWidgets('ForgotPasswordScreen muestra el mensaje del backend sin preview',
      (tester) async {
    final repository = _FakeAuthRepository();
    final router = GoRouter(
      routes: [
        GoRoute(
          path: '/',
          builder: (context, state) => Scaffold(
            body: ElevatedButton(
              onPressed: () => context.push('/forgot-password'),
              child: const Text('Recuperar'),
            ),
          ),
        ),
        GoRoute(
          path: '/forgot-password',
          builder: (context, state) => const ForgotPasswordScreen(),
        ),
      ],
    );

    await tester.pumpWidget(_appWithRouter(router, repository: repository));
    await tester.tap(find.text('Recuperar'));
    await tester.pumpAndSettle();

    await tester.enterText(
      find.widgetWithText(TextField, 'Correo electrónico'),
      'desconocido@bodega.pe',
    );
    await tester.tap(find.text('Solicitar código'));
    await tester.pumpAndSettle();

    expect(repository.forgotEmail, 'desconocido@bodega.pe');
    expect(
      find.text(
        'Si el correo está registrado, recibirás un código de recuperación.',
      ),
      findsOneWidget,
    );
    final tokenField = tester.widget<TextField>(
      find.widgetWithText(TextField, 'Código de recuperación'),
    );
    expect(tokenField.controller!.text, isEmpty);
  });

  testWidgets('InvoiceScannerScreen permite pegar texto sin botones de cámara',
      (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          productsProvider.overrideWith(
            (ref) async => (products: <ProductModel>[], fromCache: false),
          ),
        ],
        child: const MaterialApp(home: InvoiceScannerScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('1. Pega el texto de la factura'), findsOneWidget);
    expect(find.text('Cámara'), findsNothing);
    expect(find.text('Galería'), findsNothing);
    expect(find.text('Interpretar texto con IA'), findsOneWidget);

    await tester.tap(find.text('Interpretar texto con IA'));
    await tester.pump();
    expect(
      find.text('Pega el texto de la factura (mínimo 5 caracteres).'),
      findsOneWidget,
    );
  });

  testWidgets('EmptyStateView renderiza mensaje y ejecuta acción',
      (tester) async {
    var tapped = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: EmptyStateView(
            icon: Icons.inventory_2_outlined,
            title: 'Sin productos',
            message: 'Agrega tu primer producto para empezar.',
            actionLabel: 'Agregar',
            onAction: () => tapped = true,
          ),
        ),
      ),
    );

    expect(find.text('Sin productos'), findsOneWidget);
    expect(
        find.text('Agrega tu primer producto para empezar.'), findsOneWidget);
    await tester.tap(find.text('Agregar'));
    expect(tapped, isTrue);
  });

  testWidgets('KpiCard muestra valor, etiqueta y responde al toque',
      (tester) async {
    var tapped = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: KpiCard(
            label: 'Ventas de hoy',
            value: 'S/ 250.00',
            icon: Icons.point_of_sale_outlined,
            subtitle: '+12% vs ayer',
            onTap: () => tapped = true,
          ),
        ),
      ),
    );

    expect(find.text('Ventas de hoy'), findsOneWidget);
    expect(find.text('S/ 250.00'), findsOneWidget);
    expect(find.text('+12% vs ayer'), findsOneWidget);
    await tester.tap(find.text('S/ 250.00'));
    expect(tapped, isTrue);
  });
}
