# Central Library

A small SQLite catalog for answering two questions about a service. Who owns it, and when did someone last check it?

This standalone reference implementation uses fictional examples and Python 3.11 or later. It runs offline with the standard library.

## Try it

```sh
python3 catalog.py --role owner register render studio 300
python3 catalog.py stale
python3 catalog.py --role operator check render ok
python3 catalog.py list
python3 catalog.py --role owner history
python3 -m unittest -v
```

The first report lists the renderer as unknown. After a check, it drops off the stale list for five minutes. A recent failure still counts as fresh evidence. Reported health and the age of the observation are separate fields.

## Integrate it

Pass a trusted role to `run` from your application. Readers can list services and find stale observations. Operators can also report health. Owners can register services and review the event log.

The command-line role flag simulates those roles for demos. Anyone who controls the database file can change it. Authenticate callers separately before using this code in a shared service. Store only service and team slugs here.

The default database is `catalog.sqlite` in the working directory. Use `--db PATH` to choose another file. The catalog never contacts a service directly.
