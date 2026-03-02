import discord
import logging
import os
import asyncio

from dotenv import load_dotenv
from discord.ext import commands

import requests
from tqdm import tqdm
from urllib.parse import urlparse, parse_qs
from pathlib import Path

#These are the usefull functions the bot needs to run##################
def download_file(url: str, save_dir: str = "."):
    parsed = urlparse(url)
    path = parsed.path
    filename = os.path.basename(path)

    if not filename or "." not in filename:
        qs = parse_qs(parsed.query)
        if "filename" in qs:
            filename = qs["filename"][0]

    os.makedirs(save_dir, exist_ok=True)
    save_path = os.path.join(save_dir, filename)

    try:
        with requests.get(url, stream=True, timeout=30) as response:
            response.raise_for_status()
            total_size = int(response.headers.get("content-length", 0))

            with open(save_path, "wb") as f, tqdm(
                    total=total_size, unit="B", unit_scale=True, desc=filename
            ) as pbar:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        pbar.update(len(chunk))
        print("Download finished.")
    except requests.exceptions.RequestException as e:
        print("Error while trying to download:", e)
    return True

#Process Strings to remove Chars and Whitespaces we don't want
def process_strings(string):
    if string.endswith(" "):
        string = string[:-1]

    string = string.strip(")")
    return string

def is_in_forum_thread(channel):
    if isinstance(channel, discord.Thread):
        if isinstance(channel.parent, discord.ForumChannel):
            return True
    return False

def save_description_to_txt_file(content, path):
    filepath = Path(path+"/description.txt")

    with filepath.open("w", encoding="utf-8") as f:(f.write(content))

    print(f"Description safed at {path}.")
    return True

#Now the actual Bot work starts have fun :D
load_dotenv()
token = os.getenv('DISCORD_TOKEN')#get the token safed in .env file DO NOT COPY YOUR TOKEN IN HERE!!!!!

handler = logging.FileHandler(filename='discord.log', encoding='utf-8', mode='w')

intents = discord.Intents.default()
intents.guilds = True
intents.messages = True
intents.message_content = True

Whitelist = ["fiction", "nonfiction"]

bot = commands.Bot(command_prefix='>', intents=intents)

@bot.event
async def on_ready():
    print(f'Im Ready give me some Posts!')

@bot.event
async def on_message(message):
    if message.author.guild_permissions.administrator:
        if message.content.lower() == "!full_scan_and_download":
            guild = message.guild
            for category in guild.categories:
                if category.name.lower() in Whitelist:
                    for forum in category.forums:
                        for thread in forum.threads:

                            await thread.join()
                            await asyncio.sleep(2)
                            message_count = 0

                            async for post in thread.history(limit=None, oldest_first=True):
                                if post.attachments:
                                    language = post.content.split(" ")[0]
                                    book_name, author_name = thread.name.split("(")
                                    book_name = process_strings(book_name)
                                    author_name = process_strings(author_name)

                                    description = post.content

                                    for attachment in post.attachments:
                                        if message_count == 0:
                                            language = "English"
                                        save_dir = f"{thread.parent.category}/{thread.parent.name}/{author_name}/{book_name}/{language}"
                                        print(f"The File will be safed at: {save_dir}...")
                                        await asyncio.to_thread(download_file, attachment.url, save_dir)
                                        save_description_to_txt_file(description, save_dir)
                                    message_count += 1
            await bot.process_commands(message)
            print("Scan finished!")

        elif message.content == "!FULL_BACKUP_UPLOAD":
            guild = message.guild
            parent_folder = os.getcwd()
            for category in os.scandir(parent_folder):
                if category.name.lower() in Whitelist:
                    category_instance = await guild.create_category(category.name.lower()) #create category
                    for genre in os.scandir(category.path):
                        #create a forum for each genre
                        forum_instance = await category_instance.create_forum(genre.name)
                        for author in os.scandir(genre.path):
                            for book_title in os.scandir(author.path):
                                languages = ["Placeholder"]
                                for language_dir in os.scandir(book_title.path):
                                    if language_dir.name.lower() == "english":
                                        languages[0] = language_dir.path
                                    else:
                                        languages.append(language_dir.path)

                                thread_id = None
                                for language in languages:
                                    language_name = language.split("\\")[-1].lower()

                                    if language_name == "english":
                                        #Forum Title
                                        forum_title = f"{book_title.name} ({author.name})"

                                        #gather all files ready for attachment
                                        files = []
                                        for file in os.scandir(language):
                                            if file.name.endswith(".txt"):
                                                continue
                                            else:
                                                files.append(discord.File(fp=file.path))

                                        #read the txt file for the description/the content
                                        file_path = f"{language}/description.txt"
                                        with open(file_path, "r", encoding="utf-8") as description_file:
                                            content = description_file.read()  # Reads the entire file as a string

                                        #create posts with required infos
                                        thread_instance = await forum_instance.create_thread(
                                            name=forum_title,
                                            content=content,
                                            files=files
                                        )
                                        thread_id = thread_instance.thread.id
                                    elif language == "Placeholder":
                                        continue
                                    else:
                                        # gather all files ready for attachment
                                        files = []
                                        for file in os.scandir(language):
                                            if file.name.endswith(".txt"):
                                                continue
                                            else:
                                                files.append(discord.File(fp=file.path))

                                        file_path = f"{language}/description.txt"
                                        with open(file_path, "r", encoding="utf-8") as description_file:
                                            content = description_file.read()  # Reads the entire file as a string

                                        thread_instance = guild.get_thread(thread_id)
                                        await thread_instance.send(content= content,file=files[0])
                                        print("Message with Attachments was sent into thread")
        else:
            if not message.author.bot:
                if message.attachments:
                    print("Attachment found auto download will be initiated")
                    if is_in_forum_thread(message.channel):
                        if isinstance(message.channel, discord.Thread):
                            async for first_msg in message.channel.history(limit=1, oldest_first=True):
                                if message.id == first_msg.id:
                                    language = "English"
                                else:
                                    language = message.content.split(" ")[0]
                        thread = message.channel
                        book_name, author_name = thread.name.split("(")
                        author_name = process_strings(author_name)
                        book_name = process_strings(book_name)

                        for attachment in message.attachments:
                            save_dir = f"{thread.parent.category}/{thread.parent.name}/{author_name}/{book_name}/{language}"
                            print(f"The File will be safed at: {save_dir}...")
                            await asyncio.to_thread(download_file, attachment.url, save_dir)

                        if (language == "English"):
                            description = message.content
                            save_description_to_txt_file(description, save_dir)

bot.run(token, log_handler=handler, log_level=logging.DEBUG)