import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/auth_models.dart';
import '../repositories/auth_repository.dart';

final authRepositoryProvider = Provider<AuthRepository>((ref) => AuthRepository());

class AuthState {
  final bool isInitializing;
  final AuthSession? session;
  final bool isLoading;
  final String? error;

  const AuthState({
    this.isInitializing = true,
    this.session,
    this.isLoading = false,
    this.error,
  });

  bool get isAuthenticated => session != null;

  AuthState copyWith({
    bool? isInitializing,
    AuthSession? session,
    bool clearSession = false,
    bool? isLoading,
    String? error,
    bool clearError = false,
  }) {
    return AuthState(
      isInitializing: isInitializing ?? this.isInitializing,
      session: clearSession ? null : (session ?? this.session),
      isLoading: isLoading ?? this.isLoading,
      error: clearError ? null : (error ?? this.error),
    );
  }
}

class AuthNotifier extends StateNotifier<AuthState> {
  AuthNotifier(this._repo) : super(const AuthState()) {
    _init();
  }

  final AuthRepository _repo;

  Future<void> _init() async {
    final restored = await _repo.restoreSession();
    state = state.copyWith(isInitializing: false, session: restored);
  }

  Future<bool> login(String email, String password) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final session = await _repo.login(email: email, password: password);
      state = state.copyWith(isLoading: false, session: session);
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  Future<bool> register({
    required String email,
    required String fullName,
    required String password,
    required String businessName,
    String? ruc,
    String? address,
    String? phone,
  }) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final session = await _repo.register(
        email: email,
        fullName: fullName,
        password: password,
        businessName: businessName,
        ruc: ruc,
        address: address,
        phone: phone,
      );
      state = state.copyWith(isLoading: false, session: session);
      return true;
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
      return false;
    }
  }

  Future<void> refreshSession() async {
    final restored = await _repo.restoreSession();
    if (restored != null) {
      state = state.copyWith(session: restored);
    }
  }

  Future<void> logout() async {
    await _repo.logout();
    state = state.copyWith(clearSession: true, clearError: true);
  }
}

final authProvider = StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier(ref.watch(authRepositoryProvider));
});

