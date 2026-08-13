/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.test.stepdef.replay;

import static org.apache.fineract.client.feign.util.FeignCalls.ok;
import static org.assertj.core.api.Assertions.assertThat;

import io.cucumber.java.en.Given;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.When;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.apache.fineract.client.feign.FineractFeignClient;
import org.apache.fineract.client.models.GetLoansLoanIdResponse;
import org.apache.fineract.client.models.PostClientsResponse;
import org.apache.fineract.client.models.PostLoansLoanIdRequest;
import org.apache.fineract.client.models.PostLoansLoanIdTransactionsRequest;
import org.apache.fineract.client.models.PostLoansRequest;
import org.apache.fineract.client.models.PostLoansResponse;
import org.apache.fineract.test.factory.ClientRequestFactory;
import org.apache.fineract.test.factory.LoanRequestFactory;

/** Reproduces the FINERACT-2111 transaction-retrieval N+1 database query regression. */
@Slf4j
@RequiredArgsConstructor
public class Fineract2111ReplayStepDef {

    private final FineractFeignClient fineractClient;
    private final ClientRequestFactory clientRequestFactory;
    private final LoanRequestFactory loanRequestFactory;
    private Long loanId;
    private int expectedTransactionCount;
    private GetLoansLoanIdResponse retrievedLoan;

    @Given("a FINERACT-2111 active loan with {int} repayment transactions")
    public void createLoanHistory(int repaymentCount) {
        repaymentCount = configuredCount("REPLAY_2111_REPAYMENT_COUNT", repaymentCount);
        assertThat(repaymentCount).isPositive();
        PostClientsResponse client = ok(() -> fineractClient.clients().createClient(clientRequestFactory.defaultClientCreationRequest()));

        PostLoansRequest createRequest = loanRequestFactory.defaultLoansRequest(client.getClientId());
        PostLoansResponse createdLoan = ok(() -> fineractClient.loans().calculateOrSubmitLoanApplication(createRequest, Map.of()));
        loanId = createdLoan.getLoanId();

        PostLoansLoanIdRequest approveRequest = loanRequestFactory.defaultLoanApproveRequest();
        ok(() -> fineractClient.loans().handleCommandsLoan(loanId, approveRequest, Map.of("command", "approve")));

        PostLoansLoanIdRequest disburseRequest = loanRequestFactory.defaultLoanDisburseRequest();
        ok(() -> fineractClient.loans().handleCommandsLoan(loanId, disburseRequest, Map.of("command", "disburse")));

        PostLoansLoanIdTransactionsRequest repaymentRequest = loanRequestFactory.defaultRepaymentRequest().transactionAmount(1.0);
        long started = System.nanoTime();
        for (int i = 0; i < repaymentCount; i++) {
            ok(() -> fineractClient.loanTransactions().handleCommandsLoanTransaction(loanId, repaymentRequest,
                    Map.<String, Object>of("command", "repayment")));
        }
        expectedTransactionCount = repaymentCount;
        log.info("FINERACT-2111 loan history seeded: loanId={}, repayments={}, elapsedMs={}", loanId, repaymentCount,
                elapsedMillis(started));
    }

    @When("the FINERACT-2111 loan is retrieved with all transactions")
    public void retrieveLoanWithTransactions() {
        long started = System.nanoTime();
        retrievedLoan = ok(() -> fineractClient.loans().retrieveOneLoan(loanId,
                Map.of("staffInSelectedOfficeOnly", "false", "associations", "transactions")));
        log.info("FINERACT-2111 transaction retrieval completed: loanId={}, transactions={}, elapsedMs={}", loanId,
                retrievedLoan.getTransactions().size(), elapsedMillis(started));
    }

    @Then("the FINERACT-2111 response contains the complete repayment history")
    public void verifyTransactionHistory() {
        assertThat(retrievedLoan).isNotNull();
        assertThat(retrievedLoan.getTransactions()).hasSizeGreaterThanOrEqualTo(expectedTransactionCount);
    }

    private static long elapsedMillis(long started) {
        return (System.nanoTime() - started) / 1_000_000;
    }

    private static int configuredCount(String variable, int defaultValue) {
        String configured = System.getenv(variable);
        return configured == null || configured.isBlank() ? defaultValue : Integer.parseInt(configured);
    }
}
