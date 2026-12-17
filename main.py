import sys
from os import getenv
from time import time
from spreadsheet import write_spreadsheet, read_spreadsheet
from driver import setup_driver
from ticket import login_ticket, set_state, show_all_entries, normalize, wait_loading_finish, get_main_data, get_ticket_data
from utils import expire_date_days

DATA_FILE = "data.xlsx"
# Stop opening ticket pages after this many minutes so the job ends (and saves)
# well before GitHub's 6-hour limit. Tickets not reached keep last run's values.
MAX_SCRAPE_MINUTES = float(getenv("MAX_SCRAPE_MINUTES", "300"))
# Set FULL_REFRESH=true to re-open every ticket, including ones already closed.
FULL_REFRESH = getenv("FULL_REFRESH", "").lower() in ("1", "true", "yes")


def key(ticket: dict) -> str:
    return str(ticket.get("id_ticket") or "").strip()


def carry_over(old_row: dict, fresh: dict) -> dict:
    """Last run's row, updated with today's list-page values."""
    row = dict(old_row)
    for f in ("cross_street", "release_date", "response_date", "expire_date"):
        if fresh.get(f):
            row[f] = fresh[f]
    try:
        row["days_to_expire"] = str(expire_date_days(row["expire_date"]))
    except Exception:
        pass
    return row


def main():
    started = time()
    deadline = started + MAX_SCRAPE_MINUTES * 60
    username = getenv("MY_USERNAME")
    password = getenv("MY_PASSWORD")
    if not (username and password):
        print("username/password secrets not set.")
        sys.exit(1)

    previous = {} if FULL_REFRESH else read_spreadsheet(DATA_FILE)
    print(f"{len(previous)} tickets in previous {DATA_FILE} (full refresh: {FULL_REFRESH}).")

    driver = setup_driver(True)
    try:
        login_ticket(driver, username, password)
        print("connected.")
        set_state(driver, "DC")
        wait_loading_finish(driver)
        show_all_entries(driver)
        data = get_main_data(driver)
        if not data:
            # Login or page problem: keep the existing file instead of saving an empty one.
            print("ERROR: no tickets found on the list page; leaving data.xlsx unchanged.")
            sys.exit(1)

        # Closed tickets (every utility clear/marked) don't change: reuse last run's row.
        reused, new_tickets, pending = {}, [], []
        for t in data:
            old = previous.get(key(t))
            if old and old.get("status") == "closed":
                reused[key(t)] = carry_over(old, t)
            elif old:
                pending.append(t)
            else:
                new_tickets.append(t)
        print(f"{len(data)} live tickets: {len(reused)} closed (reused), "
              f"{len(new_tickets)} new, {len(pending)} pending to re-check.")

        # New tickets first, so a time cut-off only ever delays re-checks.
        scraped, not_reached = get_ticket_data(driver, new_tickets + pending, deadline)
    finally:
        driver.quit()

    rows = {}
    for raw, row in zip(scraped, normalize(scraped)):
        k = key(raw)
        if raw.get("scrape_failed") and k in previous:
            rows[k] = carry_over(previous[k], raw)  # page failed: keep last known values
        else:
            rows[k] = row
    for t in not_reached:
        k = key(t)
        rows[k] = carry_over(previous[k], t) if k in previous else normalize([t])[0]
    rows.update(reused)

    # Keep the order of the website's list.
    output = [rows[key(t)] for t in data if key(t) in rows]
    write_spreadsheet(DATA_FILE, output)
    mins = (time() - started) / 60
    print(f"saved {len(output)} tickets to {DATA_FILE} in {mins:.0f} min "
          f"({len(scraped)} opened, {len(reused)} reused, {len(not_reached)} not reached).")


def dummy_data():
    id="26051986"
    release_date= "01/23/26 12:20 pm"	
    response_date = "01/28/26 12:30 pm"
    cross_street= "QUINCY PL NW"	
    expire_date= "02/13/26 12:30 pm"
    url = "https://md.itic.occinc.com/excavatorTicketView?ienc=Sj7o4OkUbIVvLJofFsrb3IRWjRB2Z/mLDXTLUWJj1Xk="
    url2="https://md.itic.occinc.com/excavatorTicketView?ienc=XMah5PSf8nUNd8/0qy7Ln4RWjRB2Z/mLDXTLUWJj1Xk="
    ticket = dict(id_ticket=id,url=url,release_date=release_date,response_date=response_date,cross_street=cross_street,expire_date=expire_date)
    ticket2 = dict(id_ticket="26080558",url=url2,release_date=release_date,response_date=response_date,cross_street=cross_street,expire_date=expire_date)
    return [ticket, ticket2]
    

if __name__ == "__main__":
    main()
