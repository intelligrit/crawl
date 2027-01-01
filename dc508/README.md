# What Dungeon Crawl 508 adds to Crawl

This is the official [Dungeon Crawl Stone Soup](https://github.com/crawl/crawl)
with a few small changes by Intelligrit, under the same licence: GPL version 2
or later. We are not the Crawl team, so please send problems with this copy to
us and not to them.

Each branch named `dc508-VERSION` is one official release with these commits on
top. `git log VERSION..dc508-VERSION` lists them:

- **Onward:** a mode where you can pay half your score to carry on after death.
  All of it is in `crawl-ref/source/onward.cc`.
- **Every mode on the web:** fixes needed to play each mode from a web server.
- **Saving on request:** the server can ask for a save, without closing the
  game, before it freezes an idle one. All of it is in
  `crawl-ref/source/checkpoint.cc`.
- **Branding:** temporary, for our test servers.
- **Adapter:** `dc508/webserver.py` starts Crawl's web server and adds saved
  sign-ins and a note of the app each game was opened with.

## Rules

- New behavior goes in new files. Crawl's files only get short calls to them,
  added as new lines where possible.
- Every official file we change says so at the top.
- Anything that becomes part of Crawl or runs inside it is public here.
- Pages that run Crawl in a browser link to this source.

## Moving to a new official release

```sh
dc508/update 0.36.0
```

It puts the commits on that release in a separate folder, builds it and runs
Crawl's tests and ours. It changes nothing here until you take the result. If a
commit clashes, it stops and names the files.
