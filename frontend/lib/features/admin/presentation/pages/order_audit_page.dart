import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/custom_text_field.dart';

class OrderAuditPage extends ConsumerWidget {
  const OrderAuditPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('订单审核'),
        actions: [
          IconButton(
            icon: const Icon(Icons.filter_list),
            onPressed: () {
              // TODO: Show filter dialog
            },
          ),
          IconButton(
            icon: const Icon(Icons.download),
            onPressed: () {
              // TODO: Export to CSV/Excel
            },
          ),
        ],
      ),
      body: Column(
        children: [
          // Filter bar
          Padding(
            padding: const EdgeInsets.all(16),
            child: Wrap(
              spacing: 12,
              runSpacing: 12,
              children: [
                SizedBox(
                  width: 200,
                  child: SearchTextField(
                    name: 'search',
                    hintText: '订单号、用户名...',
                    onChanged: (value) {
                      // TODO: Filter orders
                    },
                  ),
                ),
                DropdownButton<String>(
                  value: 'all',
                  items: const [
                    DropdownMenuItem(value: 'all', child: Text('全部状态')),
                    DropdownMenuItem(value: 'created', child: Text('已创建')),
                    DropdownMenuItem(value: 'submitted', child: Text('已提交')),
                    DropdownMenuItem(value: 'pending', child: Text('处理中')),
                    DropdownMenuItem(value: 'filled', child: Text('已成交')),
                    DropdownMenuItem(value: 'completed', child: Text('已完成')),
                    DropdownMenuItem(value: 'failed', child: Text('失败')),
                    DropdownMenuItem(value: 'cancelled', child: Text('已取消')),
                  ],
                  onChanged: (value) {
                    // TODO: Filter by status
                  },
                ),
                DropdownButton<String>(
                  value: 'all',
                  items: const [
                    DropdownMenuItem(value: 'all', child: Text('全部类型')),
                    DropdownMenuItem(value: 'buy_usdt', child: Text('买入 USDT')),
                    DropdownMenuItem(value: 'sell_usdt', child: Text('卖出 USDT')),
                    DropdownMenuItem(value: 'buy_usdc', child: Text('买入 USDC')),
                    DropdownMenuItem(value: 'sell_usdc', child: Text('卖出 USDC')),
                  ],
                  onChanged: (value) {
                    // TODO: Filter by type
                  },
                ),
              ],
            ),
          ),
          // Order list
          Expanded(
            child: RefreshIndicator(
              onRefresh: () async {
                // TODO: Refresh order list
              },
              child: ListView.builder(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                itemCount: 10, // TODO: Replace with actual data
                itemBuilder: (context, index) => _OrderAuditItem(
                  orderId: 'ORD${DateTime.now().year}${(index + 1000).toString().padLeft(6, '0')}',
                  username: 'user${index + 1000}',
                  type: index % 2 == 0 ? 'buy_usdt' : 'sell_usdt',
                  status: ['created', 'submitted', 'pending', 'filled', 'completed', 'failed', 'cancelled'][index % 7],
                  amount: (index + 1) * 1000.0,
                  fee: (index + 1) * 5.0,
                  price: 7.2 + (index * 0.01),
                  createdAt: '2024-12-${(index + 1).toString().padLeft(2, '0')} 10:30:00',
                  updatedAt: '2024-12-${(index + 1).toString().padLeft(2, '0')} 10:35:00',
                  onTap: () => _showOrderDetailDialog(context, index),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  void _showOrderDetailDialog(BuildContext context, int index) {
    final orderId = 'ORD${DateTime.now().year}${(index + 1000).toString().padLeft(6, '0')}';
    final status = ['created', 'submitted', 'pending', 'filled', 'completed', 'failed', 'cancelled'][index % 7];

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        initialChildSize: 0.8,
        maxChildSize: 0.95,
        minChildSize: 0.6,
        expand: false,
        builder: (context, scrollController) => SingleChildScrollView(
          controller: scrollController,
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      '订单详情',
                      style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w600),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.pop(context),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              _buildInfoRow(context, '订单号', orderId, copyable: true),
              _buildInfoRow(context, '用户', 'user${index + 1000} (user${index + 1000}@example.com)'),
              _buildInfoRow(context, '类型', _getTypeText(['buy_usdt', 'sell_usdt'][index % 2])),
              _buildInfoRow(context, '状态', _getStatusText(status), valueColor: _getStatusColor(status)),
              _buildInfoRow(context, '数量', '${(index + 1) * 1000.0} USDT'),
              _buildInfoRow(context, '单价', '¥${7.2 + (index * 0.01)}'),
              _buildInfoRow(context, '手续费', '${(index + 1) * 5.0} USDT'),
              _buildInfoRow(context, '总计', '¥${((index + 1) * 1000.0) * (7.2 + (index * 0.01))}'),
              _buildInfoRow(context, '支付方式', index % 3 == 0 ? '微信支付' : (index % 3 == 1 ? '支付宝' : '银联')),
              _buildInfoRow(context, '创建时间', '2024-12-${(index + 1).toString().padLeft(2, '0')} 10:30:00'),
              _buildInfoRow(context, '更新时间', '2024-12-${(index + 1).toString().padLeft(2, '0')} 10:35:00'),
              _buildInfoRow(context, '幂等键', 'idem_${orderId}_${index}abc123', copyable: true),
              const SizedBox(height: 24),
              Text(
                '操作记录',
                style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 12),
              ..._buildAuditLogs(index),
              const SizedBox(height: 24),
              if (status == 'pending' || status == 'submitted') ...[
                Row(
                  children: [
                    Expanded(
                      child: CustomButton(
                        text: '标记完成',
                        leadingIcon: Icons.check_circle,
                        backgroundColor: Colors.green,
                        onPressed: () {
                          Navigator.pop(context);
                          // TODO: Mark as completed
                        },
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: SecondaryButton(
                        text: '标记失败',
                        leadingIcon: Icons.cancel,
                        onPressed: () {
                          Navigator.pop(context);
                          // TODO: Mark as failed
                        },
                      ),
                    ),
                  ],
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildInfoRow(BuildContext context, String label, String value, {Color? valueColor, bool copyable = false}) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 100,
            child: Text(
              label,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
              ),
            ),
          ),
          Expanded(
            child: Row(
              children: [
                Expanded(
                  child: SelectableText(
                    value,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      fontWeight: FontWeight.w500,
                      color: valueColor,
                    ),
                  ),
                ),
                if (copyable)
                  IconButton(
                    icon: const Icon(Icons.copy, size: 18),
                    onPressed: () {
                      // TODO: Copy to clipboard
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(content: Text('已复制: $value')),
                      );
                    },
                    tooltip: '复制',
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  List<Widget> _buildAuditLogs(int index) {
    final logs = [
      {'time': '10:30:00', 'action': '订单创建', 'detail': '用户发起下单，幂等键验证通过'},
      {'time': '10:30:05', 'action': '风控检查', 'detail': '通过反欺诈模型评分，风险等级：低'},
      {'time': '10:30:10', 'action': '提交交易所', 'detail': '已提交至 Binance 现货交易引擎'},
      {'time': '10:30:15', 'action': '交易所确认', 'detail': '订单已被交易所受理，订单号: 1234567890'},
    ];

    if (index % 7 > 1) {
      logs.add({'time': '10:30:20', 'action': '部分成交', 'detail': '成交 50%，剩余挂单中'});
    }
    if (index % 7 > 2) {
      logs.add({'time': '10:31:00', 'action': '完全成交', 'detail': '全部数量已成交，均价 ¥7.21'});
    }
    if (index % 7 > 3) {
      logs.add({'time': '10:31:05', 'action': '发起提币', 'detail': '自动发起提币至用户钱包地址'});
      logs.add({'time': '10:32:00', 'action': '提币完成', 'detail': '链上确认，TxHash: 0xabc123...'});
      logs.add({'time': '10:32:05', 'action': '订单完成', 'detail': '资产已到账，订单状态更新为完成'});
    }

    return logs.map((log) => _AuditLogItem(
      time: log['time']!,
      action: log['action']!,
      detail: log['detail']!,
    )).toList();
  }

  String _getTypeText(String type) {
    switch (type) {
      case 'buy_usdt': return '买入 USDT';
      case 'sell_usdt': return '卖出 USDT';
      case 'buy_usdc': return '买入 USDC';
      case 'sell_usdc': return '卖出 USDC';
      default: return type;
    }
  }

  String _getStatusText(String status) {
    switch (status) {
      case 'created': return '已创建';
      case 'submitted': return '已提交';
      case 'pending': return '处理中';
      case 'filled': return '已成交';
      case 'completed': return '已完成';
      case 'failed': return '失败';
      case 'cancelled': return '已取消';
      default: return status;
    }
  }

  Color _getStatusColor(String status) {
    switch (status) {
      case 'completed': return Colors.green;
      case 'filled': return Colors.blue;
      case 'pending':
      case 'submitted':
        return Colors.orange;
      case 'failed':
      case 'cancelled':
        return Colors.red;
      default:
        return Colors.grey;
    }
  }
}

class _AuditLogItem extends StatelessWidget {
  final String time;
  final String action;
  final String detail;

  const _AuditLogItem({
    required this.time,
    required this.action,
    required this.detail,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 2,
            height: 40,
            margin: const EdgeInsets.only(left: 8, right: 12),
            color: theme.colorScheme.primary.withValues(alpha: 0.3),
          ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(
                      time,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurface.withValues(alpha: 0.5),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                      decoration: BoxDecoration(
                        color: theme.colorScheme.primaryContainer,
                        borderRadius: BorderRadius.circular(4),
                      ),
                      child: Text(
                        action,
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: theme.colorScheme.onPrimaryContainer,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  detail,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurface.withValues(alpha: 0.7),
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

class _OrderAuditItem extends StatelessWidget {
  final String orderId;
  final String username;
  final String type;
  final String status;
  final double amount;
  final double fee;
  final double price;
  final String createdAt;
  final String updatedAt;
  final VoidCallback onTap;

  const _OrderAuditItem({
    required this.orderId,
    required this.username,
    required this.type,
    required this.status,
    required this.amount,
    required this.fee,
    required this.price,
    required this.createdAt,
    required this.updatedAt,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    Color statusColor;
    String statusText;
    switch (status) {
      case 'completed':
        statusColor = Colors.green;
        statusText = '已完成';
        break;
      case 'filled':
        statusColor = Colors.blue;
        statusText = '已成交';
        break;
      case 'pending':
      case 'submitted':
        statusColor = Colors.orange;
        statusText = status == 'pending' ? '处理中' : '已提交';
        break;
      case 'failed':
        statusColor = Colors.red;
        statusText = '失败';
        break;
      case 'cancelled':
        statusColor = Colors.grey;
        statusText = '已取消';
        break;
      default:
        statusColor = Colors.grey;
        statusText = '已创建';
    }

    String typeText;
    Color typeColor;
    if (type.startsWith('buy')) {
      typeText = '买入';
      typeColor = Colors.green;
    } else {
      typeText = '卖出';
      typeColor = Colors.red;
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
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: typeColor.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      typeText,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: typeColor,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: statusColor.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      statusText,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: statusColor,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const Spacer(),
                  Text(
                    orderId,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurface.withValues(alpha: 0.5),
                      fontFamily: 'monospace',
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  CircleAvatar(
                    radius: 18,
                    backgroundColor: theme.colorScheme.primaryContainer,
                    child: Text(
                      username[0].toUpperCase(),
                      style: theme.textTheme.titleSmall?.copyWith(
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
                          style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
                        ),
                        Text(
                          '数量: $amount ${type.contains('usdc') ? 'USDC' : 'USDT'}',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                          ),
                        ),
                      ],
                    ),
                  ),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Text(
                        '¥${amount * price}',
                        style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
                      ),
                      Text(
                        '手续费: $fee',
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: theme.colorScheme.onSurface.withValues(alpha: 0.5),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Text(
                    '创建: $createdAt',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: theme.colorScheme.onSurface.withValues(alpha: 0.5),
                    ),
                  ),
                  const SizedBox(width: 16),
                  Text(
                    '更新: $updatedAt',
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