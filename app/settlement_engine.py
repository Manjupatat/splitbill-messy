from decimal import Decimal

from app.currency_utils import as_money, round_rupees


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        amount = int(round_rupees(expense["amount"]) * 100)
        participants = expense["participants"] or list(members)
        whole_rupees, paise = divmod(amount, 100)
        share, remainder = divmod(whole_rupees, len(participants))
        balances[expense["payer"]] += amount
        for index, person in enumerate(participants):
            balances[person] -= (
                share * 100
                + (100 if index < remainder else 0)
                + (1 if index < paise else 0)
            )
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [(-balances[name], name) for name in members if balances[name] < 0]
    creditors = [(balances[name], name) for name in members if balances[name] > 0]
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        transfers.append({"from": debtor, "to": creditor, "amount": as_money(Decimal(paid) / 100)})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed == 0:
            i += 1
        if due == 0:
            j += 1
    return transfers
