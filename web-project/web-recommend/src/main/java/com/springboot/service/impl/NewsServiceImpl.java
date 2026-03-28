package com.springboot.service.impl;

<<<<<<< HEAD
=======
import com.springboot.mapper.BrowseMapper;
import com.springboot.mapper.CollectMapper;
>>>>>>> f9a0b9eec761a445c8044697a357bc8e7bc0164e
import com.springboot.mapper.NewsMapper;
import com.springboot.pojo.NewsArticle;
import com.springboot.pojo.NewsCategory;
import com.springboot.pojo.NewsPageResult;
import com.springboot.service.NewsService;
<<<<<<< HEAD
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.List;

=======
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.stream.Collectors;

@Slf4j
>>>>>>> f9a0b9eec761a445c8044697a357bc8e7bc0164e
@Service
public class NewsServiceImpl implements NewsService {

    @Autowired
    private NewsMapper newsMapper;

<<<<<<< HEAD
=======
    @Autowired
    private BrowseMapper browseMapper;

    @Autowired
    private CollectMapper collectMapper;

    @Value("${recommend.base-url:http://127.0.0.1:8001}")
    private String recommendBaseUrl;

    @Value("${recommend.rank-path:/rank}")
    private String recommendRankPath;

    @Value("${recommend.timeout-ms:1500}")
    private Integer recommendTimeoutMs;

    @Value("${recommend.candidate-pool-size:200}")
    private Integer candidatePoolSize;

    @Value("${recommend.history-size:50}")
    private Integer historySize;

>>>>>>> f9a0b9eec761a445c8044697a357bc8e7bc0164e
    @Override
    public List<NewsCategory> listCategories() {
        return newsMapper.listCategories();
    }

    @Override
    public NewsPageResult listRecommendNews(Long userId, Long categoryId, String keyword, Integer page, Integer pageSize) {
        int currentPage = (page == null || page < 1) ? 1 : page;
        int currentPageSize = (pageSize == null || pageSize < 1) ? 10 : pageSize;
        int offset = (currentPage - 1) * currentPageSize;

<<<<<<< HEAD
        if (userId != null && userId > 0) {
            Long personalizedTotal = newsMapper.countPersonalizedRecommendNews(userId, categoryId, keyword);
            if (personalizedTotal != null && personalizedTotal > 0) {
                List<NewsArticle> personalizedList = newsMapper.listPersonalizedRecommendNewsPage(userId, categoryId, keyword, offset, currentPageSize);
                return new NewsPageResult(personalizedList, personalizedTotal, currentPage, currentPageSize);
            }
        }

        Long total = newsMapper.countRecommendNews(categoryId, keyword);
        List<NewsArticle> list = newsMapper.listRecommendNewsPage(categoryId, keyword, offset, currentPageSize);
        return new NewsPageResult(list, total, currentPage, currentPageSize);
=======
        Long total = newsMapper.countRecommendNews(categoryId, keyword);
        if (total == null || total <= 0) {
            return new NewsPageResult(new ArrayList<>(), 0L, currentPage, currentPageSize);
        }

        List<NewsArticle> reranked = rerankByPython(userId, categoryId, keyword, currentPage, currentPageSize);
        if (reranked != null) {
            return new NewsPageResult(reranked, total, currentPage, currentPageSize);
        }

        // Fallback: original DB ranking
        List<NewsArticle> fallbackList = newsMapper.listRecommendNewsPage(categoryId, keyword, offset, currentPageSize);
        return new NewsPageResult(fallbackList, total, currentPage, currentPageSize);
>>>>>>> f9a0b9eec761a445c8044697a357bc8e7bc0164e
    }

    @Override
    public List<NewsArticle> listHotNews() {
        return newsMapper.listHotNews();
    }

    @Override
    public NewsArticle getNewsDetailById(Long id, Long userId) {
        newsMapper.increaseViewCount(id);
        Integer nextBrowseId = newsMapper.nextBrowseId();
        newsMapper.insertBrowse(
                nextBrowseId == null ? 1 : nextBrowseId,
                userId == null ? 0L : userId,
                id,
                LocalDateTime.now()
        );
        NewsArticle detail = newsMapper.getNewsDetailById(id);
        if (detail == null) {
            return null;
        }
        if (detail.getContent() == null || detail.getContent().trim().isEmpty()) {
            detail.setContent(detail.getSummary() == null ? "" : detail.getSummary());
        }
        return detail;
    }
<<<<<<< HEAD
=======

    private List<NewsArticle> rerankByPython(Long userId, Long categoryId, String keyword, int page, int pageSize) {
        int poolSize = Math.max(candidatePoolSize == null ? 200 : candidatePoolSize, page * pageSize);
        List<NewsArticle> candidates = newsMapper.listRecommendCandidates(categoryId, keyword, poolSize);
        if (candidates == null || candidates.isEmpty()) {
            return new ArrayList<>();
        }

        List<Long> historyNewsIds = buildHistoryNewsIds(userId);
        Map<String, Object> rankRequest = buildRankRequest(userId, historyNewsIds, candidates);

        try {
            RestTemplate restTemplate = createRestTemplate();
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(rankRequest, headers);
            String rankUrl = buildRankUrl();
            ResponseEntity<Map> responseEntity = restTemplate.postForEntity(rankUrl, entity, Map.class);
            Map body = responseEntity.getBody();
            if (body == null || body.get("items") == null) {
                log.warn("推荐重排响应为空, rankUrl={}", rankUrl);
                return null;
            }

            List<Map<String, Object>> items = (List<Map<String, Object>>) body.get("items");
            if (items == null || items.isEmpty()) {
                log.warn("推荐重排返回items为空, rankUrl={}", rankUrl);
                return null;
            }

            Map<Long, Double> scoreMap = new HashMap<>();
            for (Map<String, Object> item : items) {
                Object newsIdObj = item.get("newsId");
                Object scoreObj = item.get("score");
                if (newsIdObj == null || scoreObj == null) {
                    continue;
                }
                Long newsId = Long.valueOf(String.valueOf(newsIdObj));
                Double score = Double.valueOf(String.valueOf(scoreObj));
                scoreMap.put(newsId, score);
            }
            if (scoreMap.isEmpty()) {
                return null;
            }

            List<NewsArticle> sorted = candidates.stream()
                    .sorted(Comparator
                            .comparing((NewsArticle article) -> scoreMap.getOrDefault(article.getId(), -1_000_000_000D))
                            .reversed()
                            .thenComparing(NewsArticle::getPublishTime, Comparator.nullsLast(Comparator.reverseOrder()))
                    )
                    .collect(Collectors.toList());

            int fromIndex = Math.max(0, (page - 1) * pageSize);
            if (fromIndex >= sorted.size()) {
                return new ArrayList<>();
            }
            int toIndex = Math.min(fromIndex + pageSize, sorted.size());
            return new ArrayList<>(sorted.subList(fromIndex, toIndex));
        } catch (Exception ex) {
            log.warn("推荐重排调用失败, 触发降级, message={}", ex.getMessage());
            return null;
        }
    }

    private List<Long> buildHistoryNewsIds(Long userId) {
        Long actualUserId = userId == null ? 0L : userId;
        if (actualUserId <= 0) {
            return new ArrayList<>();
        }
        int limit = historySize == null ? 50 : Math.max(1, historySize);
        List<Long> browseIds = browseMapper.listRecentNewsIdsByUser(actualUserId, limit);
        List<Long> collectIds = collectMapper.listRecentNewsIdsByUser(actualUserId, Math.max(1, limit / 2));

        Set<Long> merged = new LinkedHashSet<>();
        if (browseIds != null) {
            merged.addAll(browseIds.stream().filter(Objects::nonNull).collect(Collectors.toList()));
        }
        if (collectIds != null) {
            merged.addAll(collectIds.stream().filter(Objects::nonNull).collect(Collectors.toList()));
        }
        return merged.stream().limit(limit).collect(Collectors.toList());
    }

    private Map<String, Object> buildRankRequest(Long userId, List<Long> historyNewsIds, List<NewsArticle> candidates) {
        Map<String, Object> req = new HashMap<>();
        req.put("requestId", UUID.randomUUID().toString());
        req.put("userId", userId == null ? 0L : userId);
        req.put("historyNewsIds", historyNewsIds == null ? new ArrayList<>() : historyNewsIds);
        req.put("topK", candidates.size());

        List<Map<String, Object>> candidateNews = new ArrayList<>();
        for (NewsArticle article : candidates) {
            Map<String, Object> item = new HashMap<>();
            item.put("id", article.getId());
            item.put("title", article.getTitle());
            item.put("summary", article.getSummary());
            item.put("content", article.getContent());
            candidateNews.add(item);
        }
        req.put("candidateNews", candidateNews);
        return req;
    }

    private RestTemplate createRestTemplate() {
        int timeout = recommendTimeoutMs == null ? 1500 : Math.max(200, recommendTimeoutMs);
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(timeout);
        factory.setReadTimeout(timeout);
        return new RestTemplate(factory);
    }

    private String buildRankUrl() {
        String base = recommendBaseUrl == null ? "http://127.0.0.1:8001" : recommendBaseUrl.trim();
        String path = recommendRankPath == null ? "/rank" : recommendRankPath.trim();
        if (!path.startsWith("/")) {
            path = "/" + path;
        }
        if (base.endsWith("/")) {
            base = base.substring(0, base.length() - 1);
        }
        return base + path;
    }
>>>>>>> f9a0b9eec761a445c8044697a357bc8e7bc0164e
}
