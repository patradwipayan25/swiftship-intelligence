"""Optional persistent local SQLite file for SQL inspection."""
import argparse
from .pipeline import connect, ingest, load_batch
from .reconcile import reconcile, summary

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",default="swiftship.sqlite",help="Path to a local SQLite database")
    args=parser.parse_args()
    con=connect(args.db)
    print("Ingest:",ingest(con,load_batch()))
    ex,eligible=reconcile(con)
    print("Summary:",summary(ex,eligible))
    con.close()

if __name__=="__main__":
    main()
