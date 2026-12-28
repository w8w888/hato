# Hato

Hato (鳩, "pigeon") is an unofficial app for Mac, Windows and Linux for [SSTP Bottle](http://bottle.mikage.to/), the message-in-a-bottle service for ukagaka desktop ghosts. It receives messages, passes them to a ghost program on your computer, sends messages, votes, and keeps a searchable log.

It isn't connected with or endorsed by SSTP Bottle's administrators.

## Status

All three versions have the same features and share one version number. This is what has been tried with the real Bottle and real ghost programs. Everything else has been tested against pretend ones.

| | Mac | Windows | Linux |
|---|---|---|---|
| Connecting and joining channels | Yes | Yes | Not yet |
| Receiving messages | Yes | Not yet | Not yet |
| Sending and voting | Not yet | Not yet | Not yet |
| Ghosts performing messages | With Utatane | With SSP 2.6.57 and 2.9.53, using sample messages | Not yet |

## Install

**[Download the latest release](https://github.com/w8w888/hato/releases/latest)**, unzip it, and move Hato wherever you like.

| | You need | The first time you open it |
|---|---|---|
| **Mac** | macOS 14 or later, and Apple's Command Line Tools (`xcode-select --install`), which include the Python it uses | macOS blocks it, because it isn't signed by a company. Go to System Settings > Privacy & Security and click **Open Anyway**. |
| **Windows** | Windows 10 (version 1903 or later) or Windows 11 | Windows may warn you for the same reason. Click **More info**, then **Run anyway**. |
| **Linux** | GTK 4 and libadwaita 1.5 or later, as in Ubuntu 24.04, Debian 13, Fedora 40 or anything newer | Install it first, as below. |

On Ubuntu, Debian and their relatives, install the `.deb`, which brings in what it needs:

```
sudo apt install ./Hato-*-linux.deb
```

On other distributions, unpack the `.tar.gz` and run `./install.sh` inside it. It installs Hato for your account only, and tells you if anything is missing. `./install.sh remove` takes it off again.

To have messages performed, also run a ghost program that listens for SSTP on port 9801, such as [Utatane](https://github.com/opera7133/Utatane) (Mac), [SSP](http://ssp.shillest.net/) (Windows) or [ninix-kagari](https://github.com/Tatakinov/ninix-kagari) (Linux). Without one, messages only appear in the window.

### Build it yourself

On a Mac:

```
git clone https://github.com/w8w888/hato.git
cd hato
mac/build.sh
```

This builds `Hato.app` and puts it in `~/Applications`, replacing any earlier copy.

On Windows, download the repository and double-click `windows\build.bat`. It makes `windows\build\Hato.exe` with the compiler that comes with Windows, so there's nothing to install.

On Linux, `linux/build.sh` makes both packages in `linux/build`. To run it without installing, use `linux/hato.py`.

## Use

Click **Get Started…** the first time to get an anonymous ID from Bottle, then tick the channels you want to join.

To back up your ID or use it on another computer, choose **Export ID…** and **Import ID…** in the File menu. The file holds only your ID. See [Your ID](MANUAL.md#your-id).

**[Read the manual](MANUAL.md)** for everything else. It's also in Hato, under Help > Hato Manual.

On a Mac or Linux, there's also an older receive-only version for the Terminal: `python3 src/hato_receiver.py`. It shares the app's ID, and only one of the two can be connected at a time.

## How it works

Hato sits between Bottle and the ghost program on your computer, which never talk to each other directly:

```mermaid
flowchart LR
    A["Someone's client"] -- "HTTP, port 80" --> S["SSTP Bottle<br>(on the internet)"]
    S -- "SLPP, port 9871" --> H["Hato"]
    subgraph PC["Your computer"]
        H -- "SSTP, port 9801" --> G["Ghost program"]
        G --> B["Your ghost speaks"]
    end
```

- **Receiving.** Hato opens one connection to Bottle and gives your ID. The connection stays open, and Bottle sends each new message down it. This protocol is called **SLPP**, and it only runs one way.
- **Sending.** Everything you tell Bottle, such as a message, a vote or which channels to join, goes to a separate web address. Bottle then broadcasts your message to everyone in the channel.
- **What's in a message.** It's a short script in **SakuraScript**: words, plus tags for poses and pauses. Bottle allows only a small, harmless set of tags. Hato checks them when you send and again when you receive.
- **Reaching the ghost.** Hato passes the script to the ghost program on your own computer, using **SSTP** (*Sakura Script Transfer Protocol*).
- **How ghosts listen.** The ghost itself doesn't. The ghost program waits on port 9801, performs what arrives, and answers with a code. If it says it's busy, Hato tries again every 5 seconds for about 5 minutes.
- **Is it peer to peer?** No. Everyone connects to Bottle's server, which passes messages along. Bottle sees your IP address, but other users don't, and nobody connects to your computer.
- **What isn't protected.** Nothing between you and Bottle is encrypted, so use a network you trust.

**[How messages travel](PROTOCOL.md)** explains all of this in detail:

| To learn about | Read |
|---|---|
| What you're connecting to, what it learns about you, and what it asks in return | [What you're connecting to](PROTOCOL.md#what-youre-connecting-to) |
| Bottle's parts, and why there are two connections | [How SSTP Bottle is set up](PROTOCOL.md#how-sstp-bottle-is-set-up) |
| What the private ID is for | [Your ID](PROTOCOL.md#your-id) |
| Every command Bottle sends or accepts, with examples | [Receiving](PROTOCOL.md#receiving-the-slpp-connection) and [Sending](PROTOCOL.md#sending-the-command-address) |
| The allowed tags | [What a message may contain](PROTOCOL.md#what-a-message-may-contain) |
| SSTP's methods and answer codes, with an example to try on your own ghost | [SSTP: talking to the ghost](PROTOCOL.md#sstp-talking-to-the-ghost) |
| Port 9801, events, and how SSP, Utatane and ninix-kagari differ | [How ghosts listen](PROTOCOL.md#how-ghosts-listen) |
| Making sure only your own computer can reach your ghost | [Keeping port 9801 private](PROTOCOL.md#keeping-port-9801-private) |
| Each step from Bottle to your ghost | [What Hato does in between](PROTOCOL.md#what-hato-does-in-between) |
| Who can see what | [Privacy and security](PROTOCOL.md#privacy-and-security) |
| What Bottle asks of other clients | [Writing your own client](PROTOCOL.md#writing-your-own-client) |

## Bottle's rules

From the [protocol spec](http://bottle.mikage.to/doc/inside/slpp.html) and [introduction](http://bottle.mikage.to/doc/start.html), last read December 28, 2026:

- **Keep one ID.** It's in a file named `luid` that only your account can read. Treat it like a password: don't share or delete it. If it's damaged, the app stops instead of asking for another.
- **A person runs it.** `robots.txt` asks automated tools to stay out of `/bottle2.cgi`, which every client needs, and out of the log pages. Don't schedule it, and don't let a script or AI assistant connect, send or vote.
- **Messages belong to their authors.** The log is for your own reading. Don't repost it. That's why exporting your ID leaves the log behind.
- **No offensive messages.** Bottle suggests watching for a while before posting.

The app says who it is in every request. It reconnects slowly (1 minute, rising to 15) and stops after 8 failed retries.

## How it handles sending

- Nothing is ever sent twice by itself. If Bottle gives no clear answer, the app says the message "may or may not have been sent".
- An identical message to the same channel is refused for 5 minutes.
- Read-only channels, channels you haven't joined and closed channels are refused.
- Emoji and other characters outside Windows Shift_JIS can't be sent.
- Hato's length limit is the same as Bottle's: 1,900 bytes, or 3,900 or 6,900 for people Bottle has raised, who can choose that in Settings.

## Your data

Your ID, settings and log stay on your computer, outside this repository: in `~/Library/Application Support/Hato` on a Mac, `%LOCALAPPDATA%\Hato` on Windows, and `~/.local/share/hato` on Linux. All use the same file formats. **Export…** writes the log as tab-separated text.

## Security

Messages come from strangers, over a connection Bottle doesn't encrypt, so anyone on the network path can read or change them, and can copy your ID.

- Only the tags Bottle allows reach the ghost. Anything else is shown but not performed.
- Messages are drawn as plain text. Links open only after you confirm the real site.
- The app doesn't listen on the network. Your ghost program does, normally for this computer only, but **ninix-kagari** lets other computers on your network connect too. Hato warns you if it finds the port open. [See how to block it](PROTOCOL.md#keeping-port-9801-private).

## Files

| Path | What it does |
|---|---|
| `VERSION`, `MANUAL.md`, `hato.jpg` | The version number, manual and icon, which all the apps use |
| `PROTOCOL.md` | How Bottle, SSTP and ghosts work |
| `src/hato_receiver.py` | Mac and Linux: the protocol, and the receive-only Terminal version |
| `src/hato_core.py` | Mac and Linux: sending, voting, the log, settings and reconnecting |
| `mac/` | Mac: the window and `build.sh` |
| `linux/` | Linux: the window, packages and installer |
| `tests/` | Mac and Linux: the tests |
| `windows/src/` | Windows: everything behind the window |
| `windows/app/` | Windows: the window, tray icon and colors |
| `windows/tests/` | Windows: the tests |
| `notes/` | What changed in each release |
| `.github/workflows/` | Builds and tests all three, and publishes them together |

The Mac version is Swift and Python. The Linux version is Python and GTK, and uses the same core as the Mac. The Windows version is C# and WPF on .NET Framework 4.8, kept to C# 5 because that's what Windows' own compiler understands.

The tests contact nothing outside your computer. On a Mac or Linux:

```
python3 tests/test_hato_receiver.py
python3 tests/test_hato_core.py
tests/check.sh                  # Mac: drives the window without showing it
xvfb-run -a python3 tests/check_linux.py /tmp      # Linux: the same
```

On Windows, `windows\tests\check.bat` runs them all.

To publish a release, change `VERSION`, write `notes/<version>.md`, and push a tag such as `v1.1`. GitHub then builds, tests and publishes all the versions together.

## Where the versions differ

- With the window closed, Hato stays in the Dock on a Mac, and near the clock on Windows. On Linux, opening it again brings it back.
- On Linux, the sidebar tucks away in a narrow window. The button at the top left brings it back.
- The list loads 100 messages at a time on a Mac or Linux, and 50 on Windows.
- The Terminal version is for Mac and Linux.

## Not included

- Downloading Bottle's past logs, because `robots.txt` asks automated tools not to. Read them in a browser.
- Switching to the ghost a message names, and connecting through a proxy.

## Picture credit

The icon, `hato.jpg`, is cropped from a plate in *Illustriertes Prachtwerk sämtlicher Taubenrassen* (1906), credited to Anton Schöner. It's listed as public domain by the [Public Domain Image Archive](https://pdimagearchive.org/images/ef2c5c18-5fe0-4dfc-b745-7d231ec30da8).

## License

[MIT](LICENSE). It covers this code only. Messages sent through Bottle belong to their authors.
