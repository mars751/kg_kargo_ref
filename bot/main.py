import os
import sys
import asyncio

import django
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, Router, F
from aiogram.enums import ChatMemberStatus, ChatType, ParseMode
from aiogram.filters import Command
from aiogram.types import Message, ChatMemberUpdated, ChatPermissions
from aiogram.client.default import DefaultBotProperties

# Django проектти ботко туташтыруу
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from asgiref.sync import sync_to_async
from botapp.models import TelegramUser, TelegramGroup, GroupMember, InviteLink, InviteLog

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
router = Router()


# =========================
# DATABASE FUNCTIONS
# =========================

@sync_to_async
def get_or_create_user(tg_user):
    user, created = TelegramUser.objects.get_or_create(
        telegram_id=tg_user.id,
        defaults={
            "username": tg_user.username,
            "full_name": tg_user.full_name,
        }
    )

    user.username = tg_user.username
    user.full_name = tg_user.full_name
    user.save()

    return user


@sync_to_async
def create_or_update_group(chat):
    group, created = TelegramGroup.objects.get_or_create(
        chat_id=chat.id,
        defaults={
            "title": chat.title,
            "route_name": chat.title,
            "required_invites": 10,
            "is_active": True,
        }
    )

    group.title = chat.title
    group.route_name = chat.title
    group.save()

    return group


@sync_to_async
def get_group(chat_id):
    return TelegramGroup.objects.filter(chat_id=chat_id, is_active=True).first()


@sync_to_async
def get_or_create_group_member(user, group):
    member, created = GroupMember.objects.get_or_create(
        user=user,
        group=group,
        defaults={
            "invite_count": 0,
            "can_write": False,
        }
    )
    return member


@sync_to_async
def save_invite_link(user, group, link):
    invite_link, created = InviteLink.objects.get_or_create(
        inviter=user,
        group=group,
        defaults={
            "invite_link": link,
            "used_count": 0,
        }
    )

    invite_link.invite_link = link
    invite_link.save()

    return invite_link


@sync_to_async
def find_inviter_by_link(link):
    return InviteLink.objects.filter(invite_link=link).select_related("inviter", "group").first()


@sync_to_async
def add_invite_count(inviter, invited_user, group):
    if inviter.telegram_id == invited_user.telegram_id:
        return None, False

    exists = InviteLog.objects.filter(
        inviter=inviter,
        invited_user=invited_user,
        group=group
    ).exists()

    if exists:
        return None, False

    InviteLog.objects.create(
        inviter=inviter,
        invited_user=invited_user,
        group=group
    )

    member, created = GroupMember.objects.get_or_create(
        user=inviter,
        group=group,
        defaults={
            "invite_count": 0,
            "can_write": False,
        }
    )

    member.invite_count += 1

    if member.invite_count >= group.required_invites:
        member.can_write = True

    member.save()

    inviter.total_invites += 1
    inviter.save()

    invite_link = InviteLink.objects.filter(
        inviter=inviter,
        group=group
    ).first()

    if invite_link:
        invite_link.used_count += 1
        invite_link.save()

    return member, True


@sync_to_async
def get_user_status(user, group):
    member, created = GroupMember.objects.get_or_create(
        user=user,
        group=group,
        defaults={
            "invite_count": 0,
            "can_write": False,
        }
    )

    return member.invite_count, member.can_write, group.required_invites


# =========================
# TELEGRAM PERMISSIONS
# =========================

async def mute_user(bot: Bot, chat_id: int, user_id: int):
    try:
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=user_id,
            permissions=ChatPermissions(
                can_send_messages=False,
                can_send_audios=False,
                can_send_documents=False,
                can_send_photos=False,
                can_send_videos=False,
                can_send_video_notes=False,
                can_send_voice_notes=False,
                can_send_polls=False,
                can_send_other_messages=False,
                can_add_web_page_previews=False,
                can_invite_users=True,
            )
        )
    except Exception as e:
        print("Mute error:", e)


async def unmute_user(bot: Bot, chat_id: int, user_id: int):
    try:
        await bot.restrict_chat_member(
            chat_id=chat_id,
            user_id=user_id,
            permissions=ChatPermissions(
                can_send_messages=True,
                can_send_audios=True,
                can_send_documents=True,
                can_send_photos=True,
                can_send_videos=True,
                can_send_video_notes=True,
                can_send_voice_notes=True,
                can_send_polls=True,
                can_send_other_messages=True,
                can_add_web_page_previews=True,
                can_invite_users=True,
            )
        )
    except Exception as e:
        print("Unmute error:", e)


# =========================
# COMMANDS
# =========================

@router.message(Command("start"))
async def start_handler(message: Message):
    await get_or_create_user(message.from_user)

    await message.answer(
        "🚚 <b>Салам!</b>\n\n"
        "Мен <b>ЖүкДос Ботмун</b>.\n\n"
        "Группага жазуу үчүн 10 досуңду чакырышың керек.\n\n"
        "Командалар:\n"
        "/my_link — жеке чакыруу ссылкаң\n"
        "/status — статусуңду көрүү\n"
        "/help — жардам"
    )


@router.message(Command("help"))
async def help_handler(message: Message):
    await message.answer(
        "📌 <b>Бот кантип иштейт?</b>\n\n"
        "1. Группага киресиң.\n"
        "2. /my_link командасын жазасың.\n"
        "3. Ссылкаңды досторуңа жибересиң.\n"
        "4. 10 досуң кирсе, жазуу укугу ачылат.\n\n"
        "Командалар:\n"
        "/my_link\n"
        "/status"
    )


@router.message(Command("register_group"))
async def register_group_handler(message: Message):
    if message.chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        await message.answer("Бул команда группа ичинде гана иштейт.")
        return

    chat_member = await message.bot.get_chat_member(
        chat_id=message.chat.id,
        user_id=message.from_user.id
    )

    if chat_member.status not in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR]:
        await message.answer("Бул команданы админ гана колдоно алат.")
        return

    group = await create_or_update_group(message.chat)

    await message.answer(
        "✅ <b>Группа базага кошулду!</b>\n\n"
        f"📌 Группа: {group.title}\n"
        f"🆔 Chat ID: <code>{group.chat_id}</code>\n"
        f"👥 Керек чакыруу саны: {group.required_invites}"
    )


@router.message(Command("my_link"))
async def my_link_handler(message: Message):
    if message.chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        await message.answer("Бул команданы группа ичинде жаз.")
        return

    group = await get_group(message.chat.id)

    if not group:
        await message.answer(
            "❌ Бул группа базага каттала элек.\n\n"
            "Группа админи /register_group командасын жазсын."
        )
        return

    user = await get_or_create_user(message.from_user)
    await get_or_create_group_member(user, group)

    invite = await message.bot.create_chat_invite_link(
        chat_id=message.chat.id,
        name=f"invite_{message.from_user.id}",
        creates_join_request=False
    )

    await save_invite_link(user, group, invite.invite_link)

    await message.answer(
        "🔗 <b>Сенин жеке чакыруу ссылкаң:</b>\n\n"
        f"{invite.invite_link}\n\n"
        "Ушул ссылканы досторуңа жибер.\n"
        "10 адам кирсе, группага жазуу укугу ачылат."
    )


@router.message(Command("status"))
async def status_handler(message: Message):
    if message.chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        await message.answer("Бул команданы группа ичинде жаз.")
        return

    group = await get_group(message.chat.id)

    if not group:
        await message.answer("❌ Бул группа базага каттала элек.")
        return

    user = await get_or_create_user(message.from_user)

    invite_count, can_write, required_invites = await get_user_status(user, group)

    left = required_invites - invite_count

    if left < 0:
        left = 0

    if can_write:
        await message.answer(
            "✅ <b>Сенин жазуу укугуң ачылган!</b>\n\n"
            f"👥 Чакырган адамдар: {invite_count}/{required_invites}"
        )
    else:
        await message.answer(
            "📊 <b>Сенин статусуң:</b>\n\n"
            f"👥 Чакырган адамдар: {invite_count}/{required_invites}\n"
            f"⏳ Дагы керек: {left}"
        )


# =========================
# NEW MEMBER JOINED
# =========================

@router.chat_member()
async def chat_member_handler(event: ChatMemberUpdated):
    old_status = event.old_chat_member.status
    new_status = event.new_chat_member.status

    user_joined = old_status in [
        ChatMemberStatus.LEFT,
        ChatMemberStatus.KICKED
    ] and new_status in [
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.RESTRICTED
    ]

    if not user_joined:
        return

    group = await get_group(event.chat.id)

    if not group:
        return

    joined_user = await get_or_create_user(event.new_chat_member.user)
    await get_or_create_group_member(joined_user, group)

    await mute_user(
        bot=event.bot,
        chat_id=event.chat.id,
        user_id=event.new_chat_member.user.id
    )

    if not event.invite_link:
        await event.bot.send_message(
            chat_id=event.chat.id,
            text=(
                f"👋 {event.new_chat_member.user.full_name} группага кошулду.\n\n"
                "Жазуу үчүн /my_link алып, 10 дос чакыруу керек."
            )
        )
        return

    invite_link_text = event.invite_link.invite_link

    invite_data = await find_inviter_by_link(invite_link_text)

    if not invite_data:
        return

    inviter = invite_data.inviter

    member, added = await add_invite_count(
        inviter=inviter,
        invited_user=joined_user,
        group=group
    )

    if not added:
        return

    if member.can_write:
        await unmute_user(
            bot=event.bot,
            chat_id=event.chat.id,
            user_id=inviter.telegram_id
        )

        await event.bot.send_message(
            chat_id=event.chat.id,
            text=(
                f"🎉 <b>{inviter.full_name}</b> 10 дос чакырды!\n\n"
                "✅ Эми группага жаза алат."
            )
        )
    else:
        left = group.required_invites - member.invite_count

        await event.bot.send_message(
            chat_id=event.chat.id,
            text=(
                f"✅ <b>{inviter.full_name}</b> дагы бир адам чакырды.\n\n"
                f"📊 Натыйжа: {member.invite_count}/{group.required_invites}\n"
                f"⏳ Дагы керек: {left}"
            )
        )


# =========================
# SIMPLE NEW MEMBER MESSAGE
# =========================

@router.message(F.new_chat_members)
async def new_members_message_handler(message: Message):
    group = await get_group(message.chat.id)

    if not group:
        return

    for new_user in message.new_chat_members:
        user = await get_or_create_user(new_user)
        await get_or_create_group_member(user, group)

        await mute_user(
            bot=message.bot,
            chat_id=message.chat.id,
            user_id=new_user.id
        )

    await message.answer(
        "👋 Жаңы мүчө кошулду.\n\n"
        "Группага жазуу үчүн /my_link алып, 10 дос чакыруу керек."
    )


# =========================
# BLOCK MESSAGES
# =========================

@router.message()
async def block_messages_handler(message: Message):
    if message.chat.type not in [ChatType.GROUP, ChatType.SUPERGROUP]:
        return

    if not message.from_user:
        return

    group = await get_group(message.chat.id)

    if not group:
        return

    chat_member = await message.bot.get_chat_member(
        chat_id=message.chat.id,
        user_id=message.from_user.id
    )

    if chat_member.status in [ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.CREATOR]:
        return

    user = await get_or_create_user(message.from_user)

    invite_count, can_write, required_invites = await get_user_status(user, group)

    if can_write:
        return

    try:
        await message.delete()
    except Exception as e:
        print("Delete error:", e)

    left = required_invites - invite_count

    if left < 0:
        left = 0

    await message.answer(
        f"⛔ <b>{message.from_user.full_name}</b>, азырынча жаза албайсың.\n\n"
        f"👥 Чакырганың: {invite_count}/{required_invites}\n"
        f"⏳ Дагы керек: {left}\n\n"
        "Ссылка алуу үчүн /my_link жаз."
    )


# =========================
# START BOT
# =========================

async def main():
    if not BOT_TOKEN:
        print("BOT_TOKEN табылган жок. .env файлын текшер.")
        return

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )

    dp = Dispatcher()
    dp.include_router(router)

    print("Бот иштей баштады...")

    await dp.start_polling(
        bot,
        allowed_updates=[
            "message",
            "chat_member",
            "my_chat_member",
        ]
    )


if __name__ == "__main__":
    asyncio.run(main())