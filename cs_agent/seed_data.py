"""演示数据生成器 - 生成模拟客服会话和知识库条目"""
import json
import random
from datetime import datetime, timedelta

SAMPLE_CONVERSATIONS = [
    {
        "customer_id": "C1001",
        "agent_name": "张小明",
        "channel": "online",
        "duration_seconds": 420,
        "resolved": False,
        "messages": [
            {"role": "customer", "content": "你好，我上周买的手机壳到现在还没收到，APP上显示已发货但物流卡了三天了，怎么回事？", "time": "09:00"},
            {"role": "agent", "content": "您好，非常抱歉给您带来不便。请问您能提供一下订单号吗？我帮您查询。", "time": "09:01"},
            {"role": "customer", "content": "订单号是 DD20240501001", "time": "09:02"},
            {"role": "agent", "content": "收到，我查看了一下，系统显示物流在5月3号到达了XX集散中心后就没了更新。可能是快递那边的问题。", "time": "09:05"},
            {"role": "customer", "content": "那怎么办啊？我等着用呢，你们到底能不能解决？", "time": "09:06"},
            {"role": "agent", "content": "您可以联系一下快递公司客服问一下具体情况。", "time": "09:08"},
            {"role": "customer", "content": "我在你们平台买的东西，你让我自己去联系快递？这也太不负责了吧！", "time": "09:09"},
            {"role": "agent", "content": "这个确实是物流环节的问题，我们这边也看不到更详细的信息...", "time": "09:11"},
            {"role": "customer", "content": "那我要退款！都等了一周了！", "time": "09:12"},
            {"role": "agent", "content": "退款需要您先申请，然后在订单详情页操作。", "time": "09:14"},
            {"role": "customer", "content": "真无语，以后不在你们平台买东西了。", "time": "09:15"},
        ]
    },
    {
        "customer_id": "C1002",
        "agent_name": "李美玲",
        "channel": "online",
        "duration_seconds": 180,
        "resolved": True,
        "messages": [
            {"role": "customer", "content": "我想问下退货的流程是什么？", "time": "14:00"},
            {"role": "agent", "content": "您好！退货流程很简单：在APP订单详情页点击申请退货，选择退货原因，提交后系统会生成退货单号。", "time": "14:01"},
            {"role": "customer", "content": "运费谁承担？", "time": "14:01"},
            {"role": "agent", "content": "如果是质量问题，我们承担来回运费；如果是个人原因退货，需要您承担寄回运费哦。", "time": "14:02"},
            {"role": "customer", "content": "那退款什么时候到账？", "time": "14:03"},
            {"role": "agent", "content": "仓库收到退货后1-3个工作日会完成退款，原路返回到您的支付账户。", "time": "14:03"},
            {"role": "customer", "content": "好的明白了，谢谢！", "time": "14:04"},
            {"role": "agent", "content": "不客气，还有其他问题可以随时联系我，祝您生活愉快！", "time": "14:04"},
        ]
    },
    {
        "customer_id": "C1003",
        "agent_name": "王大力",
        "channel": "online",
        "duration_seconds": 600,
        "resolved": False,
        "messages": [
            {"role": "customer", "content": "你们这个优惠券为什么用不了？", "time": "10:30"},
            {"role": "agent", "content": "您好，请问是什么优惠券呢？能否提供一下优惠券码？", "time": "10:31"},
            {"role": "customer", "content": "就是你们618活动发的那个满200减50的券，码是618VIP50", "time": "10:32"},
            {"role": "agent", "content": "我查一下...这个券的使用条件是满200元可用，您看一下订单金额是否满足？", "time": "10:35"},
            {"role": "customer", "content": "我订单金额230元，满足条件啊，但就是提示'优惠券不可用'", "time": "10:36"},
            {"role": "agent", "content": "可能是商品不在适用范围，这个券只适用于指定品类商品。", "time": "10:38"},
            {"role": "customer", "content": "哪些品类能用？你们有没有一个清单？", "time": "10:39"},
            {"role": "agent", "content": "这个...一般在活动页面有说明，您可以去看看。", "time": "10:42"},
            {"role": "customer", "content": "活动页面在哪？我找了半天没找到。", "time": "10:43"},
            {"role": "agent", "content": "在APP首页的轮播图那里，有个618活动入口。", "time": "10:45"},
            {"role": "customer", "content": "你们这活动规则也太复杂了，搞不懂。算了不用了。", "time": "10:47"},
            {"role": "agent", "content": "非常抱歉给您带来不好的体验，还有其他问题吗？", "time": "10:48"},
            {"role": "customer", "content": "没了，反正券也用不了。", "time": "10:49"},
            {"role": "agent", "content": "感谢您的理解，再见。", "time": "10:49"},
        ]
    },
    {
        "customer_id": "C1004",
        "agent_name": "张小明",
        "channel": "online",
        "duration_seconds": 300,
        "resolved": True,
        "messages": [
            {"role": "customer", "content": "我刚买的耳机有一个不响了，能换吗？", "time": "11:00"},
            {"role": "agent", "content": "您好，非常抱歉！请问购买多久了？能提供订单号吗？", "time": "11:01"},
            {"role": "customer", "content": "买了三天，订单号DD20240428002", "time": "11:01"},
            {"role": "agent", "content": "好的，三天内属于7天无理由退换期。我先帮您登记质量问题，安排上门取件换新，您看可以吗？", "time": "11:03"},
            {"role": "customer", "content": "可以，什么时候能取？", "time": "11:04"},
            {"role": "agent", "content": "明天上午9-12点，快递员会上门取件。新耳机预计3天内送到您手上。", "time": "11:04"},
            {"role": "customer", "content": "好的，谢谢！", "time": "11:05"},
            {"role": "agent", "content": "应该的，已为您生成了换货单号HH20240501001，您可以在APP查看进度。还有问题随时找我！", "time": "11:05"},
        ]
    },
    {
        "customer_id": "C1005",
        "agent_name": "李美玲",
        "channel": "phone",
        "duration_seconds": 480,
        "resolved": False,
        "messages": [
            {"role": "customer", "content": "我账户余额莫名其妙少了50块钱，你们是不是乱扣费？", "time": "15:00"},
            {"role": "agent", "content": "您好，别着急我帮您查一下。请问是哪个账户？手机号是多少？", "time": "15:01"},
            {"role": "customer", "content": "138xxxx1234，你看看我的余额明细。", "time": "15:02"},
            {"role": "agent", "content": "好的我看看...您的账户在5月1号有一笔50元的自动续费扣款，是VIP会员的月费。", "time": "15:04"},
            {"role": "customer", "content": "我什么时候开通的VIP会员？我怎么不知道？", "time": "15:05"},
            {"role": "agent", "content": "系统显示您在4月1号通过活动页面开通了VIP会员试用，首月免费，到期自动续费。", "time": "15:07"},
            {"role": "customer", "content": "当时没说要自动续费啊！你们这是欺诈！我要退款！还要投诉你们！", "time": "15:08"},
            {"role": "agent", "content": "非常抱歉给您带来不好的体验。我可以帮您申请取消自动续费，但这笔已扣的费用按照规则可能无法退还...", "time": "15:10"},
            {"role": "customer", "content": "什么叫按规则？我根本不知道有自动续费这回事！你们这是霸王条款！", "time": "15:11"},
            {"role": "agent", "content": "我理解您的心情，这样吧，我帮您升级到主管处理，看能不能特殊申请退款。", "time": "15:13"},
            {"role": "customer", "content": "行吧，你尽快给我处理。", "time": "15:14"},
            {"role": "agent", "content": "好的，24小时内会给您回电处理结果。", "time": "15:15"},
        ]
    },
    {
        "customer_id": "C1006",
        "agent_name": "王大力",
        "channel": "online",
        "duration_seconds": 240,
        "resolved": True,
        "messages": [
            {"role": "customer", "content": "你好，我买的衣服尺码不合适想换", "time": "16:00"},
            {"role": "agent", "content": "您好，可以的。您在APP上申请换货，选择需要换的尺码就行。", "time": "16:01"},
            {"role": "customer", "content": "换货运费谁出？", "time": "16:02"},
            {"role": "agent", "content": "尺码不合适属于个人原因，需要您承担寄回运费，我们承担重新寄出的运费。", "time": "16:02"},
            {"role": "customer", "content": "好的，那换货大概多久？", "time": "16:03"},
            {"role": "agent", "content": "仓库收到退回商品后1-2天会寄出新尺码，整体大概3-5个工作日。", "time": "16:04"},
            {"role": "customer", "content": "行，我去操作一下。", "time": "16:05"},
            {"role": "agent", "content": "好的，如果有问题随时联系我们。祝您生活愉快！", "time": "16:05"},
        ]
    },
]

SAMPLE_KNOWLEDGE_ENTRIES = [
    {
        "title": "退货流程说明",
        "content": "用户在APP订单详情页点击'申请退货'，选择退货原因和退货方式。系统生成退货单号后，用户可在7天内将商品寄回。仓库签收后1-3个工作日完成退款。",
        "category": "FAQ",
        "tags": '["退货", "退款", "售后"]',
    },
    {
        "title": "换货流程说明",
        "content": "用户在APP订单详情页点击'申请换货'，选择需要更换的规格/尺码。个人原因换货用户承担寄回运费；质量问题平台承担双向运费。仓库收到退回商品后1-2个工作日寄出新商品。",
        "category": "FAQ",
        "tags": '["换货", "售后", "尺码"]',
    },
    {
        "title": "物流查询方法",
        "content": "用户可通过以下方式查询物流：1) APP订单详情页查看物流轨迹；2) 复制物流单号到快递公司官网查询；3) 联系在线客服协助查询。物流信息一般每2-4小时更新一次。",
        "category": "FAQ",
        "tags": '["物流", "配送", "订单查询"]',
    },
    {
        "title": "VIP会员权益说明",
        "content": "VIP会员享受以下权益：全场商品9.5折、每月2张免邮券、专属客服通道、生日礼包。月费50元，支持随时取消。新用户首月免费试用。",
        "category": "产品手册",
        "tags": '["VIP", "会员", "权益", "续费"]',
    },
    {
        "title": "优惠券使用规则",
        "content": "优惠券使用需满足以下条件：1) 订单金额达到最低消费门槛；2) 商品属于优惠券适用范围（部分品类/品牌除外）；3) 优惠券在有效期内；4) 不可与其他优惠叠加使用（特殊标注除外）。如遇使用问题可联系客服核实。",
        "category": "政策",
        "tags": '["优惠券", "使用规则", "促销"]',
    },
    {
        "title": "退款到账时间说明",
        "content": "退款到账时间取决于支付方式：支付宝/微信支付1-3个工作日，银行卡3-7个工作日，平台余额即时到账。如超时未到账请先检查支付账户明细，仍未收到请联系客服核查。",
        "category": "FAQ",
        "tags": '["退款", "到账", "支付"]',
    },
    {
        "title": "自动续费管理说明",
        "content": "用户开通VIP会员等自动续费服务后，系统会在到期前24小时自动扣费续订。用户可随时在APP'我的-会员中心-自动续费管理'中关闭自动续费。关闭后不影响当前会员周期的使用。",
        "category": "产品手册",
        "tags": '["自动续费", "VIP", "会员", "扣费"]',
    },
]


def seed_database():
    """向数据库插入演示数据"""
    from database import init_db, insert_conversation, get_knowledge_entries
    from knowledge_base import add_knowledge_entry

    init_db()

    # 检查是否已有数据
    from database import count_conversations
    if count_conversations() > 0:
        print("数据库已有数据，跳过 seed。")
        return

    now = datetime.now()

    # 插入知识库条目
    print("插入知识库条目...")
    for entry in SAMPLE_KNOWLEDGE_ENTRIES:
        add_knowledge_entry(
            title=entry['title'],
            content=entry['content'],
            category=entry['category'],
            tags=json.loads(entry['tags']),
        )

    # 插入会话
    print("插入演示会话...")
    for i, conv in enumerate(SAMPLE_CONVERSATIONS):
        start_time = (now - timedelta(days=random.randint(0, 6),
                                       hours=random.randint(0, 12))).isoformat()
        end_time = (datetime.fromisoformat(start_time) + timedelta(seconds=conv['duration_seconds'])).isoformat()
        conv_id = insert_conversation({
            'customer_id': conv['customer_id'],
            'agent_name': conv['agent_name'],
            'channel': conv['channel'],
            'messages': json.dumps(conv['messages'], ensure_ascii=False),
            'start_time': start_time,
            'end_time': end_time.isoformat(),
            'duration_seconds': conv['duration_seconds'],
            'resolved': conv['resolved'],
            'flagged': False,
            'flag_reasons': '[]',
            'status': 'pending',
        })

    print(f"已插入 {len(SAMPLE_CONVERSATIONS)} 条会话, {len(SAMPLE_KNOWLEDGE_ENTRIES)} 条知识库条目。")
