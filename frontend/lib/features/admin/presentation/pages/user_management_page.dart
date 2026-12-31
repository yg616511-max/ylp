import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/custom_text_field.dart';

class UserManagementPage extends ConsumerWidget {
  const UserManagementPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('用户管理'),
        actions: [
          IconButton(
            icon: const Icon(Icons.add),
            onPressed: () => _showAddUserDialog(context),
          ),
          IconButton(
            icon: const Icon(Icons.filter_list),
            onPressed: () {
              // TODO: Show filter dialog
            },
          ),
        ],
      ),
      body: Column(
        children: [
          // Search and filter bar
          Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                Expanded(
                  child: SearchTextField(
                    name: 'search',
                    hintText: '搜索用户名、邮箱、手机号...',
                    onChanged: (value) {
                      // TODO: Filter users
                    },
                  ),
                ),
                const SizedBox(width: 12),
                DropdownButton<String>(
                  value: 'all',
                  items: const [
                    DropdownMenuItem(value: 'all', child: Text('全部状态')),
                    DropdownMenuItem(value: 'active', child: Text('正常')),
                    DropdownMenuItem(value: 'frozen', child: Text('冻结')),
                    DropdownMenuItem(value: 'pending', child: Text('待审核')),
                  ],
                  onChanged: (value) {
                    // TODO: Filter by status
                  },
                ),
              ],
            ),
          ),
          // User list
          Expanded(
            child: RefreshIndicator(
              onRefresh: () async {
                // TODO: Refresh user list
              },
              child: ListView.builder(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                itemCount: 10, // TODO: Replace with actual data
                itemBuilder: (context, index) => _UserListItem(
                  username: 'user${index + 1000}',
                  email: 'user${index + 1000}@example.com',
                  phone: '+86 138 0000 ${(index + 1000).toString().padLeft(4, '0')}',
                  status: index % 3 == 0 ? 'active' : (index % 3 == 1 ? 'frozen' : 'pending'),
                  kycStatus: index % 2 == 0 ? 'verified' : 'pending',
                  registeredAt: '2024-01-${(index + 1).toString().padLeft(2, '0')}',
                  onTap: () => _showUserDetailDialog(context, 'user${index + 1000}'),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  void _showAddUserDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('添加用户'),
        content: const Text('此功能待实现：手动添加用户账户'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('取消'),
          ),
        ],
      ),
    );
  }

  void _showUserDetailDialog(BuildContext context, String username) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        initialChildSize: 0.7,
        maxChildSize: 0.9,
        minChildSize: 0.5,
        expand: false,
        builder: (context, scrollController) => SingleChildScrollView(
          controller: scrollController,
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  CircleAvatar(
                    radius: 30,
                    backgroundColor: Theme.of(context).colorScheme.primaryContainer,
                    child: Text(
                      username[0].toUpperCase(),
                      style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                        color: Theme.of(context).colorScheme.onPrimaryContainer,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          username,
                          style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          '$username@example.com',
                          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                            color: Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.6),
                          ),
                        ),
                      ],
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.pop(context),
                  ),
                ],
              ),
              const SizedBox(height: 24),
              _DetailRow(label: '手机号', value: '+86 138 0000 0000'),
              _DetailRow(label: '注册时间', value: '2024-01-15 10:30:00'),
              _DetailRow(label: '最后登录', value: '2024-12-30 08:15:00'),
              _DetailRow(label: 'KYC 状态', value: '已认证', valueColor: Colors.green),
              _DetailRow(label: '账户状态', value: '正常', valueColor: Colors.green),
              _DetailRow(label: '角色', value: '普通用户'),
              _DetailRow(label: 'USDT 余额', value: '1,234.56'),
              _DetailRow(label: 'USDC 余额', value: '567.89'),
              const SizedBox(height: 24),
              Row(
                children: [
                  Expanded(
                    child: SecondaryButton(
                      text: '冻结账户',
                      leadingIcon: Icons.block,
                      onPressed: () {
                        Navigator.pop(context);
                        // TODO: Freeze user
                      },
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: CustomButton(
                      text: '重置密码',
                      leadingIcon: Icons.lock_reset,
                      backgroundColor: Colors.orange,
                      onPressed: () {
                        Navigator.pop(context);
                        // TODO: Reset password
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: CustomButton(
                      text: '查看订单',
                      leadingIcon: Icons.receipt_long,
                      onPressed: () {
                        Navigator.pop(context);
                        // TODO: Navigate to user orders
                      },
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: CustomButton(
                      text: '风控记录',
                      leadingIcon: Icons.security,
                      backgroundColor: Colors.red,
                      onPressed: () {
                        Navigator.pop(context);
                        // TODO: Navigate to risk logs
                      },
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DetailRow extends StatelessWidget {
  final String label;
  final String value;
  final Color? valueColor;

  const _DetailRow({
    required this.label,
    required this.value,
    this.valueColor,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 80,
            child: Text(
              label,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: theme.textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w500,
                color: valueColor,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _UserListItem extends StatelessWidget {
  final String username;
  final String email;
  final String phone;
  final String status;
  final String kycStatus;
  final String registeredAt;
  final VoidCallback onTap;

  const _UserListItem({
    required this.username,
    required this.email,
    required this.phone,
    required this.status,
    required this.kycStatus,
    required this.registeredAt,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    Color statusColor;
    String statusText;
    switch (status) {
      case 'active':
        statusColor = Colors.green;
        statusText = '正常';
        break;
      case 'frozen':
        statusColor = Colors.red;
        statusText = '冻结';
        break;
      default:
        statusColor = Colors.orange;
        statusText = '待审核';
    }

    Color kycColor;
    String kycText;
    switch (kycStatus) {
      case 'verified':
        kycColor = Colors.green;
        kycText = '已认证';
        break;
      case 'rejected':
        kycColor = Colors.red;
        kycText = '已拒绝';
        break;
      default:
        kycColor = Colors.orange;
        kycText = '待审核';
    }

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  CircleAvatar(
                    radius: 20,
                    backgroundColor: theme.colorScheme.primaryContainer,
                    child: Text(
                      username[0].toUpperCase(),
                      style: theme.textTheme.titleMedium?.copyWith(
                        color: theme.colorScheme.onPrimaryContainer,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          username,
                          style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          email,
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                          ),
                        ),
                      ],
                    ),
                  ),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: statusColor.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(12),
                    ),
                    child: Text(
                      statusText,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: statusColor,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Icon(Icons.phone, size: 14, color: theme.colorScheme.onSurface.withValues(alpha: 0.5)),
                  const SizedBox(width: 4),
                  Text(
                    phone,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                    ),
                  ),
                  const SizedBox(width: 16),
                  Icon(Icons.verified_user, size: 14, color: kycColor),
                  const SizedBox(width: 4),
                  Text(
                    'KYC: $kycText',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: kycColor,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                  const Spacer(),
                  Text(
                    '注册: $registeredAt',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurface.withValues(alpha: 0.5),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}