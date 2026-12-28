# How messages travel

This explains how a message written by a stranger ends up being spoken by the ghost on your screen: the service in the middle, the protocols on each side of it, how a ghost program listens, and what Hato does at each step.

It's for anyone curious, and for anyone writing their own client. You don't need any of it to use Hato; for that, read the [manual](MANUAL.md).

- [The short version](#the-short-version)
- [What you're connecting to](#what-youre-connecting-to)
- [Words used here](#words-used-here)
- [How SSTP Bottle is set up](#how-sstp-bottle-is-set-up)
- [Your ID](#your-id)
- [Receiving: the SLPP connection](#receiving-the-slpp-connection)
- [Sending: the command address](#sending-the-command-address)
- [What a message may contain](#what-a-message-may-contain)
- [SSTP: talking to the ghost](#sstp-talking-to-the-ghost)
- [How ghosts listen](#how-ghosts-listen)
- [What Hato does in between](#what-hato-does-in-between)
- [Privacy and security](#privacy-and-security)
- [Writing your own client](#writing-your-own-client)
- [Where this comes from](#where-this-comes-from)

## The short version

Two separate protocols are involved, and Hato sits between them.

```mermaid
flowchart LR
    A["Someone's client"] -- "1. HTTP, port 80" --> S["SSTP Bottle<br>(on the internet)"]
    S -- "2. SLPP, port 9871" --> H["Hato"]
    subgraph PC["Your computer"]
        H -- "3. SSTP, port 9801" --> G["Ghost program<br>(SSP, Utatane, ninix-kagari)"]
        G --> B["Your ghost speaks"]
    end
```

1. Someone writes a short script and their client **posts** it to Bottle.
2. Bottle **broadcasts** it to everyone connected to that channel. This uses a protocol called SLPP.
3. Your client **passes it on** to the ghost program on your own computer. This uses SSTP.

Despite its name, SSTP Bottle never speaks SSTP over the internet. SSTP is only the last step, inside your computer. Bottle never connects to your ghost, and your ghost program never connects to Bottle.

## What you're connecting to

**It's a server, not peer to peer.** Everyone connects to Bottle, and Bottle passes messages along. Your computer never connects to another user's, and theirs never connect to yours.

```mermaid
flowchart TD
    A["Person A"] <--> S(("SSTP Bottle"))
    B["Person B"] <--> S
    C["You"] <--> S
    D["Person C"] <--> S
```

| | Peer to peer | SSTP Bottle |
|---|---|---|
| Who you connect to | Other users, directly | One server |
| Who learns your IP address | The people you connect to | Bottle, but not other users |
| Does your computer accept connections? | Usually | No |
| If the middle goes down | It can often carry on | Everything stops until it's back |
| Who you have to trust | Everyone you connect to | Whoever runs the server, and the network in between |

### What happens on the network

1. **Your computer looks up the name** `bottle.mikage.to`, as a browser does for any website, and gets the server's address.
2. **Hato makes the connections, always outward.** One stays open for receiving. The others last a moment each, when you list channels, join, send or vote. Nothing connects in to you, so you don't need to open a port or change your router.
3. **Bottle answers on the connections you opened.** Your router allows that because you started them. Closing Hato closes them.
4. **The last step never leaves your computer.** Hato passes messages to your ghost program over an internal address, `127.0.0.1`, which always means "this same computer".

### It goes both ways

Connecting to a service means trusting it a little, and it trusts you a little too.

| What you should know about Bottle | What Bottle needs from you |
|---|---|
| It sees your IP address, as every website you visit does. | Its address is public so that clients can find it. That isn't an invitation to scan, test or overload it. |
| It says it uses your ID to keep internal records of who sent what. | Keep one ID, and keep it private. |
| It publishes every message in a public log, without saying who wrote it. | Leave messages where their authors put them, and don't republish the logs. |
| It doesn't show other people your IP address or your ID. | Don't try to work out who other people are, or who runs the server. |
| Its connection isn't encrypted, so it can't prove that it's really Bottle, and others on the network path can read it. | Connect slowly, one connection at a time, and stop if it isn't answering. |

Some things can't be seen from outside. The pages this guide is based on don't say how long Bottle keeps IP addresses or its internal records. If that matters to you, find out before you connect.

This guide leaves out who runs the server, where it is, and what it runs on. You don't need any of that to decide whether to use it, and sharing it could put the people behind it at risk.

## Words used here

| Word | Meaning |
|---|---|
| **Ghost** | A desktop character. Most have two: the **main** character (also called sakura, or `\0`) and a **partner** (kero, or `\1`). |
| **Ghost program** | The program that shows ghosts and performs scripts, such as SSP. Often called *baseware*. In SSTP terms, it's the server. |
| **SakuraScript** | The small language ghosts perform: words mixed with tags such as `\s[0]` (change pose) and `\w9` (pause). |
| **SSTP** | *Sakura Script Transfer Protocol.* How any program can ask a ghost to say something. It has nothing to do with Microsoft's Secure Socket Tunneling Protocol, a VPN protocol with the same initials. |
| **SLPP** | *SSTP Local Proxy Protocol.* How Bottle delivers messages to clients. The current version is 2.0. |
| **Client** | A program that connects to Bottle, such as Hato or the official SSTP Bottle Client for Windows. |
| **Channel** | A topic you can join. You receive messages only from channels you've joined. |
| **LUID** | Your private ID on Bottle. It works like a password. |
| **MID** | The unique ID of one message. |

## How SSTP Bottle is set up

SSTP Bottle has run since 2001. One address, `bottle.mikage.to`, offers three things:

| Part | Address | What it's for |
|---|---|---|
| **The SLPP server** | port 9871 | A program that's always running. It holds one open connection to each person and pushes messages down it. |
| **The command address** | `http://bottle.mikage.to/bottle2.cgi`, port 80 | An ordinary web address, called a CGI. Clients use it for everything they need to *ask* or *tell* Bottle: getting an ID, listing channels, joining, sending and voting. |
| **The website** | port 80 | Help, the protocol's documentation, and public logs of past messages. |

Why two connections? The SLPP connection only runs one way. A client can say one thing when it opens (its ID), and after that it can only listen. So anything a client wants to say goes to the command address instead. The ID ties the two together, so Bottle knows they're the same person.

Behind the scenes, the command address and the SLPP server talk to each other over a third protocol, SPCP. It never leaves Bottle's own machine, so clients never see it.

```mermaid
sequenceDiagram
    participant W as Writer's client
    participant C as Bottle's command address
    participant S as Bottle's SLPP server
    participant R as Each reader's client
    participant G as Reader's ghost program
    R->>S: Opens a connection and gives its ID
    S-->>R: 200 OK (the connection stays open)
    W->>C: sendBroadcast (ID, channel, script)
    C->>S: Hands it over inside Bottle (SPCP)
    S-->>R: broadcastMessage
    C-->>W: OK, and how many people it went to
    R->>G: SEND (SSTP, on the reader's own computer)
    G-->>R: 200 or 204 (accepted), or 409 (busy)
```

Some practical details:

- **Nothing is encrypted.** Both connections are plain text. See [Privacy and security](#privacy-and-security).
- **All text is Windows Shift_JIS** (code page 932), with CR+LF line endings. Characters outside it, such as emoji, can't be sent.
- **There's no history in the protocol.** You receive what's sent while you're connected. Past messages are only in the public logs on the website.
- **There are no private messages.** Everything goes to a whole channel.
- **Maintenance** starts at 4:00 a.m. Japan time on the 4th of each month and takes about an hour. Existing connections stay open, but you can't send, vote or get a new ID during it.

## Your ID

Before anything else, a client needs a **LUID** ("long user ID"). It asks for one once, with the `getNewId` command, and keeps it for good. Bottle asks clients not to get a new one for each connection.

- It's a string of about 80 letters, digits and dots.
- There's no account, name or email behind it.
- Bottle allows one SLPP connection per ID at a time.
- Anyone who has it can use Bottle as you, so it's never shown to other people.

Bottle also keeps a separate internal ID for each sender. The protocol has a field for it, `SenderUID`, but Bottle leaves it out of messages so that nobody can tell which ones came from the same person.

## Receiving: the SLPP connection

SLPP looks like a web request whose answer never ends.

**1. The client connects** to port 9871 and posts its ID:

```
POST / HTTP/1.0
Content-Length: 82
Connection: close

(your LUID)
```

**2. Bottle answers**, and leaves the connection open:

```
HTTP/1.0 200 OK
Content-Type: text/plain; charset=Shift_JIS
Pragma: no-cache
Cache-Control: no-cache
```

**3. Commands arrive** as things happen. Each is a block of lines, separated by one or more blank lines. The first line is the command's name and the rest are `Key: Value` pairs:

```
broadcastMessage
MID: (the message's ID)
Channel: 駅前繁華街
IfGhost: なる
Script: \t\h\s[0]こんばんは。\w9\u\s[10]おう。\e
```

The keys can come in any order, the same key can appear more than once, and lines without a colon should be ignored.

| Command | What it means | Values |
|---|---|---|
| `broadcastMessage` | A message in a channel you've joined | `MID`, `Channel`, `Script`, and sometimes `IfGhost` (the ghost it was written for) |
| `forceBroadcastMessage` | A notice from Bottle's administrators to everyone | `MID`, and `Script` (for the ghost), `DialogMessage` (for a dialog box), or both |
| `channelList` | The channels you're now in. This is how joining is confirmed. | `Num`, and an `Entry` for each: `name (people)` |
| `channelUsers` | How many people are in a channel. Sent whenever it changes. | `Channel`, `Num` |
| `allUsers` | How many people are connected in total | `Num` |
| `forceBroadcastInformation` | News about an earlier message, such as its votes | `Type` (`Vote` or `Agree`), `MID`, `Num` |
| `broadcastInformation` | The same, for one channel | `Channel`, `Type`, and whatever that type needs |
| `closeChannel` | A channel has been closed, so stop sending to it | `Channel` |

**4. Staying connected.** In practice, a blank line arrives about once a minute even when nobody is talking. That's how a client can tell a quiet evening from a dead connection. Hato treats three silent minutes as a disconnection.

## Sending: the command address

Everything else is an ordinary HTTP POST to `/bottle2.cgi`. The body isn't form data. It's the same `Key: Value` lines:

```
Command: sendBroadcast
Agent: (the client's name and version)
LUID: (your LUID)
Channel: 駅前繁華街
Ghost: なる
Talk: \t\h\s[0]こんばんは。\w9\u\s[10]おう。\e
```

And Bottle's answer:

```
Command: sendBroadcast
Result: OK
Num: 42
Channel: 駅前繁華街
```

Every request needs `Command` and `Agent`, and all but `getNewId` need `LUID`. `Result` is `OK` or `Err`. After an `Err`, `ExtraMessage` usually gives the reason in Japanese.

| Command | What it does | You send | You get back |
|---|---|---|---|
| `getNewId` | Creates an ID | | `NewID` |
| `getChannels` | Lists the open channels | | `Count`, then for each channel (`CH1_`, `CH2_`…) `name`, `info`, `ghost` (its usual ghost), `count` (people), `nopost` (`1` if it's read-only) and `warnpost` (`1` if clients should ask before sending) |
| `setChannels` | Joins channels | `Num`, and an `Entry` for each channel | Just `OK`. The real confirmation is a `channelList` on the other connection. |
| `sendBroadcast` | Sends a message | `Channel`, `Talk` (the script) and, if you like, `Ghost` | `Num` (how many people it went to), `Channel` |
| `voteMessage` | Votes for or agrees with a message | `MID`, `VoteType` (`Vote` or `Agree`) | `Votes` (the new count). Voting twice is an `Err`. |

Some things to know:

- **`setChannels` replaces the whole list.** Any channel you leave out is one you've left. To leave them all, send `Num: 0`.
- **Votes and agreements differ.** Messages with votes are featured on Bottle's website. Agreements aren't, so people use them for quick reactions and polls.
- **`Ghost` is only the main character's name.** Leave it out to use the channel's usual ghost.
- **Length is limited.** The normal limit is 1,900 bytes, and most Japanese characters take two. It rises to 3,900 and then 6,900 for people whose messages earn a lot of votes, and it's reviewed at each month's maintenance. Bottle keeps track of this, and the protocol has no command that asks for your limit.

### Where the spec and the official client differ

Bottle's spec and version 2.75 of its official client disagree in two places:

- **Connecting:** the spec shows `POST /`, and the client sends `POST / HTTP/1.0`. Hato uses the second.
- **Joining channels:** the spec says `Entry: name`, and the client sends `Ch1: name`, `Ch2: name`. Hato uses the first. If Bottle refuses it or doesn't confirm within 15 seconds, Hato tries the second once.

## What a message may contain

A message is SakuraScript, but only a small, harmless part of it. Full SakuraScript can open websites, change settings and trigger actions in a ghost. Bottle allows only these tags, and requires clients to refuse to send any others:

| Tag | What it does |
|---|---|
| `\t` | Asks that nothing interrupts this script. Bottle suggests always starting with it. |
| `\h`, `\u` | Switches to the main character, or to the partner |
| `\s[4]` | Changes pose. `0` is normal, and `10` is the partner's normal. |
| `\n`, `\n[half]` | Starts a new line, or a half-height one |
| `\w1` to `\w9` | Pauses. `\w9` is about half a second. |
| `\c` | Clears the speech bubble |
| `\_q` | Shows text at once instead of letter by letter, until the next `\_q` |
| `\_s` | Both characters speak together, until the next `\_s` |
| `\URL[…]` | Offers links. This is Bottle's own tag, so clients have to convert it. |
| `\e` | Ends the script |
| `\\`, `\%` | A plain backslash or percent sign |

It also allows placeholders such as `%username`, `%hour` and `%month`. The reader's own ghost fills these in. If a message says `%username`, each reader sees the name their own ghost calls them, and nothing goes back to the writer.

`\URL` comes in two forms, and a message can have only one:

```
\URL[http://example.com/]
\URL[No thanks][http://example.com/a][First][http://example.com/b][Second]
```

## SSTP: talking to the ghost

Now the message is on your computer, and the client needs a ghost to perform it. That's what SSTP is for. It's older than Bottle and separate from it: any program can use it to make a ghost say something, such as a mail checker or a music player.

SSTP looks like HTTP. The client connects to the ghost program, sends one request that ends with a blank line, gets one answer, and disconnects. This is what Hato sends for the message above:

```
SEND SSTP/1.4
Sender: SSTP Bottle / 駅前繁華街 / なる
Option: nobreak
Script: \t\h\s[0]こんばんは。\w9\u\s[10]おう。\e
X-Bottle-IfGhost: なる
Charset: UTF-8
```

And a typical answer:

```
SSTP/1.4 204 No Content
```

| Line | What it's for |
|---|---|
| `SEND SSTP/1.4` | The method and version. The answer's version may be different, which is normal. |
| `Sender` | Who's asking. The ghost program can show it with the message. |
| `Option: nobreak` | Finish what the ghost is already saying first, then perform this. Without it, the new script can cut the old one off. |
| `Script` | What to perform. |
| `X-Bottle-IfGhost` | The ghost the message was written for. This is Hato's own note, and ghost programs ignore it. |
| `Charset` | How the text is encoded. It's required, and UTF-8 is recommended. |

SSTP has a real `IfGhost` line, which picks a script by which ghost is on screen. Hato doesn't use it. Bottle passes on only the main character's name, and its spec warns that `IfGhost` doesn't work with only that. Hato compares the names itself instead.

### The other methods

| Method | What it's for |
|---|---|
| `SEND` | Performs a script. |
| `NOTIFY` | Tells the ghost that something happened, such as a song starting, and lets it decide what to say. The current reference treats `SEND` and `NOTIFY` as the same thing. |
| `COMMUNICATE` | Says something *to* the ghost, as if you'd typed it in its chat box. Ghosts can also use it to talk to each other. |
| `EXECUTE` | Asks the ghost program for something without making the ghost speak, such as `GetName` or `GetVersion`. |
| `GIVE` | An old way to hand a ghost some text or a song title. It's no longer used. |

Hato uses only `SEND` and `EXECUTE`. It asks two questions with `EXECUTE`: which ghost is on screen, and where that ghost's pictures are, so it can tell which poses it has.

### What the answers mean

| Code | Meaning | What Hato does |
|---|---|---|
| `200`, `204` | Accepted, with or without something to report | Moves on to the next message |
| `210` | Accepted, but interrupted | Moves on |
| `400` | The request was malformed | Tells you |
| `408` | The ghost didn't respond in time | Tells you |
| `409` | Busy: performing something that can't be interrupted, or handling another request | Tries again every 5 seconds, up to 60 times |
| `413` | Too long | Tells you |
| `420` | The ghost's settings refuse it | Tells you |
| `501` | Not supported | Tells you |
| `503` | The program is open, but can't take requests right now. Usually, no ghost is on screen. | Tells you once, and keeps messages in the window |
| `512` | The ghost is minimized or hidden | Tells you once, and keeps messages in the window |

`409` is common on a busy channel. Most Bottle messages start with `\t`, which asks not to be interrupted, so the next message has to wait its turn.

### Try it yourself

This makes your own ghost say hello. It contacts nothing outside your computer. Open a ghost program first, then run it with Python 3:

```python
import socket

request = "\r\n".join([
    "SEND SSTP/1.4",
    "Charset: UTF-8",
    "Sender: My first SSTP",
    r"Script: \h\s[0]Hello!\w9\u\s[10]Hi there.\e",
    "", "",
])
with socket.create_connection(("127.0.0.1", 9801), 5) as s:
    s.sendall(request.encode("utf-8"))
    print(s.recv(4096).decode("utf-8", "replace"))
```

## How ghosts listen

A ghost doesn't listen for anything itself. It's a folder of pictures, settings and dialogue. The **ghost program** does the listening, for whichever ghosts are on screen.

```mermaid
flowchart TD
    N["Request arrives on port 9801"] --> C{"Can a ghost<br>take it now?"}
    C -- "No" --> E["Answers 409, 503 or 512"]
    C -- "Yes" --> K{"Script or event?"}
    K -- "Script" --> P["Performs the script:<br>words, poses and pauses"]
    K -- "Event" --> S["Asks the ghost's own<br>dialogue engine (SHIORI)"]
    S --> P
```

- **It waits on TCP port 9801** of your own computer. SSP can also use 9821. The original port, 11000, was dropped because security software mistook it for malware.
- **A script is performed directly.** Bottle messages always arrive this way.
- **An event goes to the ghost's dialogue engine**, called SHIORI. It gets the event's name and details, and answers with a script of its own. That's how a ghost can react in character. If it has nothing to say, the request can include a script to use instead.
- **Nothing is saved up.** If no ghost program is open, the connection simply fails. That's why Hato keeps its own log.

SSTP can also arrive in other ways, which Hato doesn't use:

- **Direct SSTP** (Windows only) sends the same text as a window message, straight to one ghost's window. The sender finds that window in a shared list the ghost program keeps in memory, called the FMO. It's faster, and it can choose between several ghosts.
- **SSTP over HTTP** (SSP and Utatane) puts the same text inside a web request to `http://localhost:9801/api/sstp/v1`, for apps written in JavaScript. The HTTP answer is always `200`, so the real result has to be read from the text inside it.

### The three programs Hato is meant for

These are separate programs by other people. Hato doesn't include or install them.

| | [SSP](http://ssp.shillest.net/) | [Utatane](https://github.com/opera7133/Utatane) | [ninix-kagari](https://github.com/Tatakinov/ninix-kagari) |
|---|---|---|---|
| Runs on | Windows | Mac | Linux mainly, and also Windows and FreeBSD |
| What it is | A ghost program for Windows | A ghost program for Mac | A free, open-source program, continuing one from the early 2000s called ninix |
| Port | 9801, and 9821 | 9801 | 9801 |
| Who can connect | This computer only, unless you change its settings | This computer only | **Any computer on your network**. See [below](#keeping-port-9801-private). |
| Tested with Hato | Yes | Yes | Not yet, only its code was read |

### Keeping port 9801 private

An open port isn't dangerous by itself. What matters is **who can reach it**. A program can open a port for this computer only (`127.0.0.1`), or for every network the computer is on.

- **Hato opens no ports**, so it adds nothing for others to connect to.
- **SSP and Utatane** open 9801 for this computer only. SSP lets you change that, and it's best not to.
- **ninix-kagari** opens it for every network, as of its code from December 15, 2026, and has no setting to change that. Someone on the same Wi-Fi could make your ghost say things or ask it questions. A home router normally stops people elsewhere on the internet.

**Hato warns you** when it finds the port open to your network. It checks once each time it runs, when it first finds a ghost program. It can only see whether the port is open, not whether a firewall is already blocking it, so you can turn the warning off with **Don't Warn Me Again**.

To check for yourself, open your ghost program and run one of these:

- **Windows** (Command Prompt): `netstat -an | findstr :9801`
- **Mac:** `lsof -nP -iTCP:9801 -sTCP:LISTEN`
- **Linux:** `ss -ltn 'sport = :9801'`

`127.0.0.1:9801` is private. `0.0.0.0:9801`, `*:9801` or `[::]:9801` is open to your network.

If it's open and you use SSP, first look in SSP's own settings for one that accepts SSTP from other computers, and turn it off. Otherwise, block the port with your firewall. Hato can't do this for you, because the port belongs to the ghost program. Your ghost still receives messages, because those come from inside your computer.

- **Ubuntu, Debian and others with `ufw`:** `sudo ufw deny 9801/tcp`. This only works while `ufw` is on, which `sudo ufw status` tells you. Turning it on also blocks other incoming connections, such as remote logins.
- **Fedora and others with `firewalld`:** `sudo firewall-cmd --permanent --add-rich-rule='rule port port="9801" protocol="tcp" drop'`, then `sudo firewall-cmd --reload`.
- **Windows:** in Windows Security, open **Firewall & network protection**, then **Allow an app through firewall**, and untick the ghost program.
- **Mac:** in System Settings, open **Network**, then **Firewall**. Turn it on, and under **Options**, block incoming connections for the ghost program.

Some differences Hato allows for:

- Utatane shows an error box and stops if a script uses a pose the ghost doesn't have, so Hato leaves those poses out.
- Utatane tries reading text as UTF-8 first, whatever `Charset` says, so Hato always sends UTF-8.
- SSP 2.6.57 crashes if it's asked `GetName` while it's still opening. Hato asks for the property `currentghost.sakuraname` first, which is safe.

## What Hato does in between

From Bottle to your ghost, in order:

1. **Reads the block** and converts it from Shift_JIS. Oversized blocks end the connection.
2. **Drops repeats**, using the message's ID. The same message can arrive twice around a reconnection.
3. **Saves and shows it**, as plain text.
4. **Checks every tag** against [the list above](#what-a-message-may-contain). If a script has any other tag, or hidden control characters, none of it goes to the ghost. You still see it in the window.
5. **Converts `\URL`** into ordinary text showing the addresses, so nothing can be opened by accident. `\URL[No thanks][http://example.com/a][First]` becomes `\_q\n{http://example.com/a}(First)\_q`.
6. **Applies your settings**: every message, only ones written for your ghost, or none.
7. **Leaves out poses** your ghost doesn't have.
8. **Sends it with SSTP**, one at a time and in order. Up to 100 messages can wait.

When you send, it checks the tags, characters and length first, shows you a preview, and asks. Then it posts the message **once**. If the answer never comes, it can't know whether Bottle got it, so it says so and doesn't try again by itself. Your own message then comes back to you over SLPP like everyone else's, and Hato matches it to the copy in your log.

Hato's length limit matches Bottle's: 1,900 bytes, or 3,900 or 6,900 if Bottle has raised yours and you've chosen that in Settings. Bottle has the last word, and Hato shows its reason if it refuses.

If the connection drops, Hato waits 1 minute, then 2, 4, 8 and 15, with a few random seconds added so that everyone doesn't come back at once. It stops after 8 failed retries in a row.

## Privacy and security

**What other people can see:** your message, the channel, the time and the ghost you wrote it for. They can't see who sent it, or who received it. Messages also go into Bottle's public log, and can't be taken back.

**What Bottle can see:** as with any internet service, your IP address, along with your ID, the name of your client, when you're connected, and what you send. See [It goes both ways](#it-goes-both-ways).

**What anyone on the network path can see:** everything. Neither connection is encrypted, so someone on the same public Wi-Fi could read messages, copy your ID, or change what you receive. A client can't fix that, so use a network you trust.

**What a message can do to your computer:** make your ghost talk. A client must treat every message as untrusted, even one that seems to come from Bottle, because it could have been changed on the way. That's why Hato checks tags when it receives messages, not only when it sends them.

**What Hato opens:** outgoing connections to Bottle on ports 80 and 9871, and to your own computer on port 9801. It opens no ports and accepts no connections.

## Writing your own client

Bottle's spec lists what a client must do:

- Understand `broadcastMessage`, `forceBroadcastMessage`, `channelList` and `closeChannel`.
- Convert `\URL` correctly, if it passes messages to a ghost.
- Refuse to send tags Bottle doesn't allow, if it can send.

Among other things, it also asks, but doesn't require, that clients try again after a `409`, check tags on messages they receive, and choose the right ghost when a message names one.

Please also:

- **Get one ID and keep it.** Save it before you do anything else.
- **Reconnect slowly**, and give up eventually.
- **Give your client's real name** in `Agent`.
- **Test against a pretend server**, not the real one. Real people read everything that's sent. `tests/test_hato_receiver.py` and `windows/tests/Pretend.cs` show how Hato does it.
- **Leave out automation.** Bottle's `robots.txt` asks automated tools to stay out of the command address and the logs. A person should be the one connecting, sending and voting.
- **Don't republish logs.** Messages belong to the people who wrote them, and Bottle asks that its logs are only for personal use.

In this repository, the protocol is in [`src/hato_receiver.py`](src/hato_receiver.py) (Mac and Linux) and [`windows/src/Bottle.cs`](windows/src/Bottle.cs) (Windows), and the ghost side of the Windows version is in [`windows/src/Ghost.cs`](windows/src/Ghost.cs).

## Where this comes from

Read on December 28, 2026. All but the last two are in Japanese.

- [SSTP Bottle's protocol spec](http://bottle.mikage.to/doc/inside/slpp.html): SLPP, the command address, and what clients must do.
- [SSTP Bottle's introduction](http://bottle.mikage.to/doc/start.html): allowed tags, length limits, maintenance, and rules about logs.
- [UKADOC's SSTP reference](https://ssp.shillest.net/ukadoc/manual/spec_sstp.html) and [its page on the shared list of ghosts](https://ssp.shillest.net/ukadoc/manual/spec_fmo_mutex.html).
- [Utatane's SSTP compatibility notes](https://github.com/opera7133/Utatane/blob/main/Docs/Reference/UKADOC-SSTP-Compatibility.md).
- [ninix-kagari's source code](https://github.com/Tatakinov/ninix-kagari), which was read but not run.
- Hato's own code and tests, for everything about Hato, the once-a-minute blank line, and how the official client 2.75 differs from the spec.

The examples are made up. No real messages or IDs appear here.
