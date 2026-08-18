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
package org.apache.fineract.portfolio.loanaccount.api;

import jakarta.ws.rs.GET;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import java.math.BigDecimal;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.apache.fineract.portfolio.loanaccount.domain.LoanAmortizationAllocationMappingRepository;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** Bounded replay-only entry point for FINERACT-2348's real amortization-allocation repository query. */
@Path("/v1/internal/replay/amortization-allocation")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.amortization-index.enabled", havingValue = "true")
public class ReplayAmortizationAllocationApiResource {

    private static final int MAX_ITERATIONS = 20;

    private final PlatformSecurityContext securityContext;
    private final LoanAmortizationAllocationMappingRepository repository;

    @GET
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, Object> replayAmortizationAllocation(@QueryParam("loanId") Long loanId,
            @QueryParam("baseTransactionId") Long baseTransactionId,
            @QueryParam("iterations") Integer iterations) {
        securityContext.authenticatedUser();
        final int selectedIterations = iterations == null ? 3 : iterations;
        if (loanId == null || loanId <= 0 || baseTransactionId == null || baseTransactionId <= 0 || selectedIterations <= 0
                || selectedIterations > MAX_ITERATIONS) {
            throw new IllegalArgumentException(
                    "loanId and baseTransactionId must be positive and iterations must be between 1 and " + MAX_ITERATIONS);
        }
        BigDecimal amount = BigDecimal.ZERO;
        for (int i = 0; i < selectedIterations; i++) {
            amount = repository.calculateAlreadyAmortizedAmount(baseTransactionId, loanId);
        }
        return Map.of("loanId", loanId, "baseTransactionId", baseTransactionId, "iterations", selectedIterations, "amount", amount);
    }
}
