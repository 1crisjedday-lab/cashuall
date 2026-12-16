class UserModel {
  final int id;
  final String email;
  final String fullName;
  final bool isActive;

  const UserModel({
    required this.id,
    required this.email,
    required this.fullName,
    required this.isActive,
  });

  factory UserModel.fromJson(Map<String, dynamic> json) {
    return UserModel(
      id: json['id'] as int,
      email: json['email'] as String,
      fullName: json['full_name'] as String,
      isActive: json['is_active'] as bool? ?? true,
    );
  }
}

class BusinessModel {
  final int id;
  final String name;
  final String? ruc;
  final String? address;
  final String? phone;
  final String currency;
  final bool allowNegativeStock;

  const BusinessModel({
    required this.id,
    required this.name,
    this.ruc,
    this.address,
    this.phone,
    required this.currency,
    required this.allowNegativeStock,
  });

  factory BusinessModel.fromJson(Map<String, dynamic> json) {
    return BusinessModel(
      id: json['id'] as int,
      name: json['name'] as String,
      ruc: json['ruc'] as String?,
      address: json['address'] as String?,
      phone: json['phone'] as String?,
      currency: json['currency'] as String? ?? 'S/',
      allowNegativeStock: json['allow_negative_stock'] as bool? ?? false,
    );
  }
}

class AuthSession {
  final String role;
  final UserModel user;
  final BusinessModel business;

  const AuthSession({
    required this.role,
    required this.user,
    required this.business,
  });

  bool get isAdmin => role == 'admin';

  factory AuthSession.fromJson(Map<String, dynamic> json) {
    return AuthSession(
      role: json['role'] as String,
      user: UserModel.fromJson(json['user'] as Map<String, dynamic>),
      business: BusinessModel.fromJson(json['business'] as Map<String, dynamic>),
    );
  }
}

class ForgotPasswordResult {
  final String message;
  final String? resetTokenPreview;

  const ForgotPasswordResult({
    required this.message,
    this.resetTokenPreview,
  });

  factory ForgotPasswordResult.fromJson(Map<String, dynamic> json) {
    return ForgotPasswordResult(
      message: json['message'] as String? ?? '',
      resetTokenPreview: json['reset_token_preview'] as String?,
    );
  }
}

class BusinessMemberModel {
  final int id;
  final int userId;
  final String email;
  final String fullName;
  final String role;
  final bool isActive;

  const BusinessMemberModel({
    required this.id,
    required this.userId,
    required this.email,
    required this.fullName,
    required this.role,
    required this.isActive,
  });

  factory BusinessMemberModel.fromJson(Map<String, dynamic> json) {
    return BusinessMemberModel(
      id: json['id'] as int,
      userId: json['user_id'] as int,
      email: json['email'] as String,
      fullName: json['full_name'] as String,
      role: json['role'] as String,
      isActive: json['is_active'] as bool? ?? true,
    );
  }
}

