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
package org.apache.fineract.infrastructure.core.api;

import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.cob.loan.ApplyChargeToOverdueLoansBusinessStep;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.apache.fineract.portfolio.loanaccount.domain.Loan;
import org.apache.fineract.portfolio.loanaccount.domain.LoanRepository;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/** Bounded replay-only entry point for FINERACT-1678's per-loan COB query amplification. */
@Path("/v1/internal/replay/overdue-cob")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.overdue-cob.enabled", havingValue = "true")
public class ReplayOverdueCobApiResource {

    private static final int MAX_ITERATIONS = 500;

    private final PlatformSecurityContext securityContext;
    private final LoanRepository loanRepository;
    private final ApplyChargeToOverdueLoansBusinessStep businessStep;

    @GET
    @Produces(MediaType.APPLICATION_JSON)
    @Transactional
    public Map<String, Object> replayOverdueCob(@QueryParam("loanId") Long loanId, @QueryParam("iterations") Integer iterations) {
        securityContext.authenticatedUser();
        final int selectedIterations = iterations == null ? 100 : iterations;
        if (loanId == null || selectedIterations <= 0 || selectedIterations > MAX_ITERATIONS) {
            throw new IllegalArgumentException("loanId is required and iterations must be within 1.." + MAX_ITERATIONS);
        }
        final Loan loan = loanRepository.findById(loanId).orElseThrow(() -> new IllegalArgumentException("Loan does not exist: " + loanId));
        final long started = System.nanoTime();
        for (int iteration = 0; iteration < selectedIterations; iteration++) {
            businessStep.execute(loan);
        }
        return Map.of("loanId", loanId, "iterations", selectedIterations, "durationMs",
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started));
    }
}
