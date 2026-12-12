import os


def format_summary(group_name, transfers):
    currency = os.getenv("SPLITBILL_CURRENCY", "Rs")
    if not transfers:
        return group_name + " is settled"
    bits = [group_name]
    for transfer in transfers:
        message = (
            transfer["from"]
            + " pays "
            + transfer["to"]
            + " "
            + currency
            + " "
            + transfer["amount"]
        )
        bits.append(message)
    return " | ".join(bits)
