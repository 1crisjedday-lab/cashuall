import 'package:dio/dio.dart';

import '../core/errors/api_exception.dart';
import '../core/network/api_client.dart';
import '../core/storage/local_database.dart';
import '../models/auth_models.dart';

class AuthRepository {
  final ApiClient _client = ApiClient.instance;

  Future<AuthSession> register({
    required String email,
    required String fullName,
    required String password,
    required String businessName,
    String? ruc,
    String? address,
    String? phone,
  }) async {
    try {
      final res = await _client.dio.post('/auth/register', data: {
        'email': email,
        'full_name': fullName,
        'password': password,
        'business_name': businessName,
        'ruc': ruc,
        'address': address,
        'phone': phone,
      });
      await _client.saveTokens(
        res.data['access_token'] as String,
        res.data['refresh_token'] as String,
      );
      return AuthSession.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<AuthSession> login({
    required String email,
    required String password,
  }) async {
    try {
      final res = await _client.dio.post('/auth/login', data: {
        'email': email,
        'password': password,
      });
      await _client.saveTokens(
        res.data['access_token'] as String,
        res.data['refresh_token'] as String,
      );
      return AuthSession.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<AuthSession?> restoreSession() async {
    final token = await _client.getAccessToken();
    if (token == null || token.isEmpty) return null;
    try {
      final userRes = await _client.dio.get('/auth/me');
      final bizRes = await _client.dio.get('/business');
      final membersRes = await _client.dio.get('/business/members');
      final user = UserModel.fromJson(userRes.data as Map<String, dynamic>);
      final business = BusinessModel.fromJson(bizRes.data as Map<String, dynamic>);
      final members = (membersRes.data['items'] as List<dynamic>)
          .map((e) => BusinessMemberModel.fromJson(e as Map<String, dynamic>))
          .toList();
      final me = members.firstWhere(
        (m) => m.userId == user.id,
        orElse: () => BusinessMemberModel(
          id: 0,
          userId: user.id,
          email: user.email,
          fullName: user.fullName,
          role: 'worker',
          isActive: true,
        ),
      );
      return AuthSession(role: me.role, user: user, business: business);
    } catch (_) {
      return null;
    }
  }

  Future<ForgotPasswordResult> forgotPassword(String email) async {
    try {
      final res = await _client.dio.post('/auth/forgot-password', data: {'email': email});
      return ForgotPasswordResult.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> resetPassword({
    required String email,
    required String resetToken,
    required String newPassword,
  }) async {
    try {
      await _client.dio.post('/auth/reset-password', data: {
        'email': email,
        'reset_token': resetToken,
        'new_password': newPassword,
      });
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<UserModel> updateProfile(String fullName) async {
    try {
      final res = await _client.dio.patch('/auth/me', data: {'full_name': fullName});
      return UserModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> changePassword(String currentPassword, String newPassword) async {
    try {
      await _client.dio.post('/auth/change-password', data: {
        'current_password': currentPassword,
        'new_password': newPassword,
      });
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<BusinessModel> updateBusiness(Map<String, dynamic> data) async {
    try {
      final res = await _client.dio.patch('/business', data: data);
      return BusinessModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<List<BusinessMemberModel>> listMembers() async {
    try {
      final res = await _client.dio.get('/business/members');
      return (res.data['items'] as List<dynamic>)
          .map((e) => BusinessMemberModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<BusinessMemberModel> addMember({
    required String email,
    required String fullName,
    required String password,
    required String role,
  }) async {
    try {
      final res = await _client.dio.post('/business/members', data: {
        'email': email,
        'full_name': fullName,
        'password': password,
        'role': role,
      });
      return BusinessMemberModel.fromJson(res.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> seedDemoData() async {
    try {
      await _client.dio.post('/auth/demo-seed');
    } on DioException catch (e) {
      throw ApiException.fromDioError(e);
    }
  }

  Future<void> logout() async {
    final refreshToken = await _client.getRefreshToken();
    try {
      await _client.dio.post(
        '/auth/logout',
        data: refreshToken == null ? null : {'refresh_token': refreshToken},
      );
    } catch (_) {}
    await _client.clearTokens();
    await LocalDatabase.instance.clearAll();
  }
}

