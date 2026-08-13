@Replay @FINERACT-2111
Feature: FINERACT-2111 loan transaction retrieval database regression

  Scenario: Retrieving a long loan history performs per-transaction relationship queries
    Given a FINERACT-2111 active loan with 180 repayment transactions
    When the FINERACT-2111 loan is retrieved with all transactions
    Then the FINERACT-2111 response contains the complete repayment history
