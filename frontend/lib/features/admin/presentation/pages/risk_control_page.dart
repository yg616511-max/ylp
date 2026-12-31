import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';

class RiskControlPage extends ConsumerWidget {
  const RiskControlPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('风控中心'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () {
              // TODO: Refresh risk data
            },
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Risk Overview Cards
            Text(
              '风险概览',
              style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 12),
            _buildRiskOverviewGrid(context),
            const SizedBox(height: 24),

            // Risk Rules
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  '风控规则',
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
                ),
                CustomButton(
                  text: '新增规则',
                  leadingIcon: Icons.add,
                  onPressed: () => _showRuleDialog(context),
                ),
              ],
            ),
            const SizedBox(height: 12),
            _buildRiskRulesList(context),
            const SizedBox(height: 24),

            // Alerts
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  '风控告警',
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
                ),
                TextButton(
                  onPressed: () {
                    // TODO: View all alerts
                  },
                  child: const Text('查看全部'),
                ),
              ],
            ),
            const SizedBox(height: 12),
            _buildAlertsList(context),
            const SizedBox(height: 24),

            // Blacklist/Whitelist
            Row(
              children: [
                Expanded(
                  child: _buildListCard(
                    context,
                    title: '黑名单',
                    icon: Icons.block,
                    color: Colors.red,
                    count: 23,
                    onTap: () => _showListDialog(context, '黑名单'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _buildListCard(
                    context,
                    title: '白名单',
                    icon: Icons.verified,
                    color: Colors.green,
                    count: 156,
                    onTap: () => _showListDialog(context, '白名单'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildRiskOverviewGrid(BuildContext context) {
    final theme = Theme.of(context);
    final cards = [
      {'title': '今日拦截', 'value': '1,234', 'change': '+12%', 'icon': Icons.shield, 'color': Colors.blue},
      {'title': '高风险用户', 'value': '56', 'change': '-3%', 'icon': Icons.warning, 'color': Colors.orange},
      {'title': '异常交易', 'value': '89', 'change': '+5%', 'icon': Icons.flag, 'color': Colors.red},
      {'title': '规则命中率', 'value': '94.2%', 'change': '+0.5%', 'icon': Icons.analytics, 'color': Colors.green},
    ];

    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 2,
        crossAxisSpacing: 12,
        mainAxisSpacing: 12,
        childAspectRatio: 1.5,
      ),
      itemCount: cards.length,
      itemBuilder: (context, index) {
        final card = cards[index];
        final color = card['color'] as Color;
        return Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: color.withValues(alpha: 0.15),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Icon(
                        card['icon'] as IconData,
                        color: color,
                        size: 20,
                      ),
                    ),
                    const Spacer(),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                      decoration: BoxDecoration(
                        color: (card['change'] as String).startsWith('+')
                            ? Colors.green.withValues(alpha: 0.15)
                            : Colors.red.withValues(alpha: 0.15),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Text(
                        card['change'] as String,
                        style: theme.textTheme.bodySmall?.copyWith(
                          color: (card['change'] as String).startsWith('+') ? Colors.green : Colors.red,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                Text(
                  card['value'] as String,
                  style: theme.textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 4),
                Text(
                  card['title'] as String,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildRiskRulesList(BuildContext context) {
    final rules = [
      {
        'name': '大额交易拦截',
        'description': '单笔交易超过 50,000 USDT 需人工审核',
        'status': 'enabled',
        'hitCount': 234,
        'lastTriggered': '2024-12-30 08:15:00',
      },
      {
        'name': '高频交易限制',
        'description': '同一用户 1 分钟内超过 10 笔订单触发限流',
        'status': 'enabled',
        'hitCount': 1567,
        'lastTriggered': '2024-12-30 09:30:00',
      },
      {
        'name': '新用户首单限额',
        'description': '注册 24 小时内用户单笔限额 5,000 USDT',
        'status': 'enabled',
        'hitCount': 89,
        'lastTriggered': '2024-12-30 07:45:00',
      },
      {
        'name': '异常地址监控',
        'description': '提币地址匹配已知黑名单地址库',
        'status': 'enabled',
        'hitCount': 12,
        'lastTriggered': '2024-12-29 22:10:00',
      },
      {
        'name': '设备指纹校验',
        'description': '同一设备登录多个账号触发风控',
        'status': 'disabled',
        'hitCount': 0,
        'lastTriggered': '—',
      },
    ];

    return Column(
      children: rules.map((rule) => _RiskRuleCard(
        name: rule['name'] as String,
        description: rule['description'] as String,
        status: rule['status'] as String,
        hitCount: rule['hitCount'] as int,
        lastTriggered: rule['lastTriggered'] as String,
        onToggle: () {
          // TODO: Toggle rule
        },
        onEdit: () {
          // TODO: Edit rule
        },
      )).toList(),
    );
  }

  Widget _buildAlertsList(BuildContext context) {
    final alerts = [
      {
        'title': '用户 user1234 触发大额交易拦截',
        'level': 'high',
        'time': '2024-12-30 08:15:00',
        'status': 'pending',
      },
      {
        'title': '检测到疑似洗钱地址 0xabc123...',
        'level': 'critical',
        'time': '2024-12-30 07:30:00',
        'status': 'processing',
      },
      {
        'title': '用户 user5678 单日交易笔数异常',
        'level': 'medium',
        'time': '2024-12-30 06:45:00',
        'status': 'resolved',
      },
      {
        'title': '新设备登录：user9012 从新 IP 登录',
        'level': 'low',
        'time': '2024-12-30 05:20:00',
        'status': 'ignored',
      },
    ];

    return Column(
      children: alerts.map((alert) => _AlertCard(
        title: alert['title'] as String,
        level: alert['level'] as String,
        time: alert['time'] as String,
        status: alert['status'] as String,
        onTap: () {
          // TODO: View alert detail
        },
      )).toList(),
    );
  }

  Widget _buildListCard(
    BuildContext context, {
    required String title,
    required IconData icon,
    required Color color,
    required int count,
    required VoidCallback onTap,
  }) {
    return Card(
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            children: [
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: color.withValues(alpha: 0.15),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(icon, color: color, size: 28),
              ),
              const SizedBox(height: 12),
              Text(
                '$count',
                style: Theme.of(context).textTheme.headlineMedium?.copyWith(
                  fontWeight: FontWeight.w700,
                  color: color,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                title,
                style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 4),
              Text(
                '点击管理',
                style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: Theme.of(context).colorScheme.onSurface.withValues(alpha: 0.5),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showRuleDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('新增风控规则'),
        content: const Text('此功能待实现：配置风控规则参数'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('取消'),
          ),
        ],
      ),
    );
  }

  void _showListDialog(BuildContext context, String type) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('管理$type'),
        content: Text('此功能待实现：$type的增删改查'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('关闭'),
          ),
        ],
      ),
    );
  }
}

class _RiskRuleCard extends StatelessWidget {
  final String name;
  final String description;
  final String status;
  final int hitCount;
  final String lastTriggered;
  final VoidCallback onToggle;
  final VoidCallback onEdit;

  const _RiskRuleCard({
    required this.name,
    required this.description,
    required this.status,
    required this.hitCount,
    required this.lastTriggered,
    required this.onToggle,
    required this.onEdit,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isEnabled = status == 'enabled';

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Text(
                            name,
                            style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
                          ),
                          const SizedBox(width: 8),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                            decoration: BoxDecoration(
                              color: isEnabled
                                  ? Colors.green.withValues(alpha: 0.15)
                                  : Colors.grey.withValues(alpha: 0.15),
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Text(
                              isEnabled ? '启用' : '禁用',
                              style: theme.textTheme.bodySmall?.copyWith(
                                color: isEnabled ? Colors.green : Colors.grey,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(
                        description,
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
                      '命中: $hitCount 次',
                      style: theme.textTheme.bodySmall?.copyWith(
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                    Text(
                      '上次: $lastTriggered',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: theme.colorScheme.onSurface.withValues(alpha: 0.5),
                      ),
                    ),
                  ],
                ),
                const SizedBox(width: 12),
                Switch(
                  value: isEnabled,
                  onChanged: (_) => onToggle(),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: [
                TextButton.icon(
                  icon: const Icon(Icons.edit, size: 18),
                  label: const Text('编辑'),
                  onPressed: onEdit,
                ),
                const SizedBox(width: 8),
                TextButton.icon(
                  icon: const Icon(Icons.history, size: 18),
                  label: const Text('历史'),
                  onPressed: () {
                    // TODO: View rule history
                  },
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _AlertCard extends StatelessWidget {
  final String title;
  final String level;
  final String time;
  final String status;
  final VoidCallback onTap;

  const _AlertCard({
    required this.title,
    required this.level,
    required this.time,
    required this.status,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    Color levelColor;
    String levelText;
    switch (level) {
      case 'critical':
        levelColor = Colors.red;
        levelText = '严重';
        break;
      case 'high':
        levelColor = Colors.deepOrange;
        levelText = '高';
        break;
      case 'medium':
        levelColor = Colors.orange;
        levelText = '中';
        break;
      default:
        levelColor = Colors.grey;
        levelText = '低';
    }

    Color statusColor;
    String statusText;
    switch (status) {
      case 'pending':
        statusColor = Colors.orange;
        statusText = '待处理';
        break;
      case 'processing':
        statusColor = Colors.blue;
        statusText = '处理中';
        break;
      case 'resolved':
        statusColor = Colors.green;
        statusText = '已解决';
        break;
      default:
        statusColor = Colors.grey;
        statusText = '已忽略';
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
                      color: levelColor.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      levelText,
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: levelColor,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                  const Spacer(),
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
                ],
              ),
              const SizedBox(height: 8),
              Text(
                title,
                style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Icon(Icons.access_time, size: 14, color: theme.colorScheme.onSurface.withValues(alpha: 0.5)),
                  const SizedBox(width: 4),
                  Text(
                    time,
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